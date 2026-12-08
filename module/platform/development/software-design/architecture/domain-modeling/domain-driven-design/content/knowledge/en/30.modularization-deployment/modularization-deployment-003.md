# Controlling Internal APIs and Access Between Modules

In Domain-Driven Design, a module is a technical boundary that helps protect the model and clarify which parts of the system can be used from outside. When multiple modules reside in the same application, the ability to call a class or package does not mean a module should be allowed to depend on it. The goal of module design is to channel dependencies through intentional APIs, keeping domain invariants and language where they are owned.

This topic falls within `DOMAIN_DRIVEN_DESIGN`: translating business understanding into models and a ubiquitous language, then organizing those models into boundaries that can evolve and deploy more independently. Therefore, controlling APIs between modules is not merely a matter of `public` versus `private`; it is how domain boundaries become boundaries that the compiler, packages, and architecture can protect.

## Learning Objectives

After this lesson, you will be able to:

- distinguish public API, internal API, and implementation details of a module;
- identify which module owns a business rule and which modules merely consume its capability;
- design dependencies so they pass only through stable contracts;
- use package visibility and the Java Module System to restrict access when appropriate;
- prevent internal Entities, Aggregates, ORM models, or mutable objects from leaking across boundaries;
- choose among direct calls, application services, query contracts, domain events, and adapters when two modules must communicate;
- enforce unidirectional dependencies and detect dependency cycles;
- prepare boundaries in case a modular monolith is split into separate deployments without rewriting domain models;
- distinguish technical access control between modules from authorization of users or actors.

## 1. What is an inter-module API?

A module's API is the set of capabilities the module intentionally allows external code to use. An API can be an interface, a command, a query, a DTO, a domain event, or an application service. What decides whether a component belongs to the API is architectural intent and ownership, not merely the `public` modifier.

For example, the following class can be compiled against from another package:

```java
public class PricingEngine {
    public Money calculate(Product product, Customer customer) {
        // ...
    }
}
```

However, if `PricingEngine` is an implementation detail of the Pricing module, making it `public` increases the surface area other modules can depend on. When its signature, constructor, or calculation logic changes, many callers can be affected.

An intentional API is usually smaller:

```java
public interface PriceQuote {
    Quote quote(ProductId productId, CustomerId customerId);
}
```

The implementation can change while callers only know the `PriceQuote` contract.

The key point is that the API must express the business capability or use case consumers need, rather than exposing the producer's internal structure.

## 2. Three layers of access control to distinguish

In a Java system, there are at least three control layers to consider.

| Layer | Question | Typical mechanisms | Goal |
|---|---|---|---|
| Source/package | Can code in another package call it? | `private`, package-private, `protected`, `public` | Hide implementation details |
| Build/module | Can module A compile with a dependency on B? | Gradle/Maven dependencies, Java `module-info.java` | Control dependencies |
| Runtime/deployment | Can a component call the running service? | network, service account, gateway, ACL | Control boundaries at deployment |

These three layers complement each other. A `public` class in an unexported package can still be restricted by the Java Module System. Conversely, an HTTP endpoint secured at runtime can still create excessive coupling if its contract exposes the entire internal model.

In this lesson, "access between modules" primarily refers to code dependencies and visibility. User authorization is a separate concern: it decides which actor is permitted to perform a business action.

## 3. Technical boundaries must serve domain boundaries

DDD distinguishes a bounded context from a module. A bounded context is the semantic boundary of a model; a module is a mechanism for organizing code and dependencies. The two concepts can map one-to-one, though they do not have to.

For example, an e-commerce system may have:

```text
Sales Context
 ├── Order
 ├── CustomerOrderPolicy
 └── Checkout

Pricing Context
 ├── PriceList
 ├── DiscountPolicy
 └── PriceQuote

Inventory Context
 ├── StockItem
 └── Reservation
```

A modular monolith might organize them into:

```text
application/
  sales/
  pricing/
  inventory/
```

Each module should own the model of its corresponding context. If `sales` needs a product price, it should request a capability provided by `pricing`, rather than directly reading `DiscountPolicy` or `PriceList`.

A simple principle is: the module that owns a business rule decides the API that allows other modules to request that rule be applied.

## 4. Public API and internal API

A module typically has three groups of components:

1. **Public API**: contracts that consumers are allowed to depend on.
2. **Internal API**: contracts used only within the module or among tightly controlled packages.
3. **Implementation details**: classes, fields, mappers, repository implementations, ORM models, and helpers that consumers must not know about.

This can be modeled with the structure:

```text
pricing
├── api
│   ├── PriceQuote.java          <-- public contract
│   ├── ProductId.java           <-- public value used by contract
│   └── Quote.java               <-- public result
├── application
│   └── PricingApplicationService.java
├── domain
│   ├── PriceList.java            <-- internal domain model
│   ├── DiscountPolicy.java       <-- internal domain rule
│   └── Money.java                <-- internal value object if no export needed
└── infrastructure
    └── JpaPriceListRepository.java
```

Consumers only need to know `api`. When another module imports `domain.DiscountPolicy`, the boundary has been breached even if the code still runs.

## 5. Small APIs reduce coupling

A good API answers the exact need of the consumer.

For example, a Sales use case only needs the final price:

```java
public interface PriceQuoteService {
    PriceQuote quote(ProductId productId, CustomerId customerId);
}
```

This API is better than exposing:

```java
public interface PricingInternals {
    PriceList loadPriceList(ProductId productId);
    DiscountPolicy loadDiscountPolicy(CustomerId customerId);
    List<PromotionRule> loadPromotions(ProductId productId);
}
```

The second API forces the consumer to know Pricing's internal structure. When Pricing changes how promotions are stored or how policies are combined, the consumer must change as well.

You can test API quality by asking: "If the internal implementation changes completely, can the consumer keep its code unchanged?" If the answer is no, review the boundary.

## 6. Do not export an Entity just because a consumer needs a few fields

Entities typically hold invariants and behavior belonging to the module that owns them. Returning an Entity across a boundary easily creates bidirectional coupling.

Example of what not to do:

```java
public interface CustomerService {
    Customer findCustomer(CustomerId id);
}
```

If `Customer` is an Aggregate of the Customer context, Sales can start calling Customer's domain methods, reading its state, and depending on the aggregate's structure.

Instead, the contract can return a small projection:

```java
public record CustomerCreditStatus(
    CustomerId customerId,
    boolean allowed,
    Money availableCredit
) {}

public interface CreditCheck {
    CustomerCreditStatus check(CustomerId customerId, Money orderTotal);
}
```

The consumer receives the exact information needed to continue its use case. Ownership of the Customer aggregate stays in the Customer module.

## 7. Do not let ORM models become the API

A common mistake is using persistence entities as contracts between modules:

```java
// Should not be used as a cross-module API.
@Entity
public class OrderJpaEntity {
    @Id
    private UUID id;

    private String status;
    private BigDecimal total;
}
```

If another module receives `OrderJpaEntity`, database structure, annotations, and ORM lifecycle become dependencies of the consumer.

Boundaries should use DTOs or values designed for the contract:

```java
public record OrderSummary(
    OrderId orderId,
    OrderStatus status,
    Money total
) {}
```

Persistence can change from JPA to JDBC or a document store while the API stays intact.

## 8. Package-private is a very useful DDD tool

By default, Java allows classes without an access modifier to be accessed only by classes in the same package. This is a simple way to keep implementation details inside a package.

Example:

```java
package com.example.pricing.domain;

final class DiscountCalculator {
    Money calculate(Price price, DiscountPolicy policy) {
        // implementation detail
    }
}
```

Consumers in other packages cannot call `DiscountCalculator` directly.

An application service can serve as the entry point:

```java
package com.example.pricing.application;

public final class PricingApplicationService {
    private final PriceRepository prices;
    private final DiscountPolicyProvider policies;

    public PricingApplicationService(
        PriceRepository prices,
        DiscountPolicyProvider policies
    ) {
        this.prices = prices;
        this.policies = policies;
    }

    public PriceQuote quote(ProductId productId, CustomerId customerId) {
        // load aggregate/domain data, invoke domain behavior,
        // and return a stable API result.
    }
}
```

Point to remember: `public` should be used because a consumer needs that capability, not because the IDE or framework wants convenient access.

## 9. The Java Module System can reinforce boundaries

When a project uses the Java Platform Module System, `module-info.java` lets you declare which packages are exported.

Example Pricing API module:

```java
module com.example.pricing.api {
    exports com.example.pricing.api;
}
```

Consumer:

```java
module com.example.sales {
    requires com.example.pricing.api;
}
```

The Pricing implementation can live in another module and not export the domain package:

```java
module com.example.pricing.impl {
    requires com.example.pricing.api;
}
```

When a package is not exported, code in another module cannot import types from that package just because those types are declared `public`.

This turns boundaries into something verifiable at compile time.

## 10. Export little, require accurately

A good `module-info.java` usually has minimal `exports` and clear dependencies.

Example:

```java
module com.example.sales {
    requires com.example.pricing.api;
    requires com.example.inventory.api;

    exports com.example.sales.api;
}
```

Here Sales can use the APIs of Pricing and Inventory while exporting its own API. Packages like `sales.domain`, `sales.application.internal`, and `sales.infrastructure` do not become contracts for other modules.

If a module must `requires` very many other modules, that is a signal to review responsibilities. A module with too many incoming and outgoing dependencies is often playing too large a central role or exposing too many details.

## 11. Dependencies should point toward stable contracts

A healthy dependency has the form:

```text
Sales application
      |
      v
Pricing API
      |
      v
Pricing implementation
```

Sales should not cut through the API to reach the implementation:

```text
Sales
  |
  +----> PricingApi
  |
  +----> PricingJpaRepository     X
  |
  +----> DiscountPolicyImpl      X
```

Consumers should depend on what is stable, and producers remain free to change the implementation.

In DDD, "stable" does not mean the API never changes. It means the API changes according to consumer business needs and is managed as a contract, rather than changing accidentally due to implementation refactoring.

## 12. Dependency cycles indicate unclear boundaries

Example:

```text
Order -> Customer -> Order
```

If both modules need to call each other's implementations directly, a dependency cycle can appear at build time or runtime.

Cycles can be broken by identifying the capability one side genuinely needs:

```text
Order ----> Customer Credit API
```

Or by using domain events:

```text
Order --OrderPlaced--> Event Bus --> Customer/Notification/Inventory
```

Events fit when consumers do not need a synchronous result within the same call. Do not use events merely to hide a synchronous dependency that the use case genuinely requires.

## 13. Choose communication styles based on business needs

Not every cross-module call should become HTTP or an event.

| Need | Suitable mechanism | Example |
|---|---|---|
| Immediate result needed | Synchronous API | checking credit limit |
| Requesting an action | Command/Application API | reserve inventory |
| Only prepared data needed | Query/Projection | reading CustomerCreditStatus |
| Announcing an event that occurred | Domain/Event integration | OrderPlaced |
| Two models with different languages | Adapter/ACL | Money/Customer mapping |
| Module extracted into separate process | HTTP/gRPC/message broker | Pricing service |

What must stay stable is the contract and ownership, whereas the transport can change.

## 14. Application services are a good entry point to a module

An application service orchestrates use cases and keeps domain objects inside the module.

```java
public final class ReserveInventoryService {
    private final InventoryRepository repository;

    public ReservationResult reserve(
        ProductId productId,
        Quantity quantity,
        ReservationId reservationId
    ) {
        StockItem stock = repository.get(productId);
        stock.reserve(reservationId, quantity);
        repository.save(stock);

        return ReservationResult.accepted(
            reservationId,
            productId,
            quantity
        );
    }
}
```

The external API only sees `reserve` and `ReservationResult`. It does not need to know where `StockItem` is stored or which methods check invariants.

## 15. Commands and Queries should have separate contracts

A module can separate commands and queries to avoid turning its API into a "god interface".

```java
public record ReserveStock(
    ProductId productId,
    Quantity quantity,
    ReservationId reservationId
) {}

public record ReservationResult(
    ReservationId reservationId,
    ReservationStatus status
) {}

public interface InventoryCommands {
    ReservationResult reserve(ReserveStock command);
}

public interface InventoryQueries {
    StockAvailability availability(ProductId productId);
}
```

Consumers depend only on the part they need. This also makes it easy to notice when a module is misused: if Sales begins reading all of Inventory's tables or repositories directly, the boundary has been broken.

## 16. Cross-module DTOs should be immutable

DTOs crossing boundaries should minimize mutable state.

```java
public record StockAvailability(
    ProductId productId,
    int availableUnits
) {}
```

A `record` clarifies the intent that data is a value passed across a contract. On Java versions that do not support records, use immutable classes with `final` fields and no setters.

Mutable DTOs raise difficult questions: which module has the right to mutate the object, and where do those mutations take effect? When boundaries are clear, incoming and outgoing data should have clear ownership.

## 17. Do not use a shared mutable model to "save mapping"

Two modules might share a `Customer` class to save a few lines of mapper code. The price is that both are locked into one model.

Example:

```text
Customer module
      |
      +---- shared Customer class <---- Sales
      |
      +---- Marketing
```

If Customer adds state for Marketing, Sales can be impacted even though Sales has no need for it. The shared model becomes a point of coupling.

If two modules have different meanings, let each module keep its own model and map at the boundary:

```text
Customer domain ----> CustomerProfileContract ----> Sales
```

Mapping is not always useless overhead. It is where you confirm that two models carry different semantics.

## 18. Anti-Corruption Layer protects the consumer's model

When a module must use an API with a different language, an adapter can translate that contract into concepts the consumer understands.

```text
Sales Domain
    |
    v
PricingGateway
    |
    v
Pricing API
```

Example:

```java
public interface SalesPriceCalculator {
    Money calculateTotal(ProductId productId, CustomerId customerId);
}

final class PricingGateway implements SalesPriceCalculator {
    private final PriceQuoteService pricing;

    @Override
    public Money calculateTotal(
        ProductId productId,
        CustomerId customerId
    ) {
        PriceQuote quote = pricing.quote(productId, customerId);
        return quote.total();
    }
}
```

If Pricing changes its calling style or terminology, Sales only modifies the adapter. The Sales domain does not need to learn Pricing's internal structure.

## 19. API boundaries do not replace invariant ownership

Suppose Inventory has the invariant "cannot reserve more than the available quantity". Sales must not load `StockItem`, decrement the quantity, and call `save` directly.

Wrong boundary:

```java
StockItem stock = inventoryRepository.find(productId);
stock.availableUnits -= requested;
inventoryRepository.save(stock);
```

Better is asking Inventory to perform the behavior:

```java
ReservationResult result = inventoryCommands.reserve(
    new ReserveStock(productId, quantity, reservationId)
);
```

Invariants belong to the module owning the Aggregate. The consumer requests a capability rather than re-implementing the producer's rules.

## 20. Do not duplicate business rules just because the current API is awkward

If Sales has to write:

```java
if (stock.availableUnits() >= quantity
        && !stock.isLocked()
        && !stock.isExpired()) {
    // reserve
}
```

then Sales has begun owning part of Inventory's invariants. The API should provide behavior at the right level:

```java
inventoryCommands.reserve(command);
```

If a consumer needs too much information to decide whether to call a producer, review ownership and the use case. The producer may need to provide a capability or a decision API instead of exposing raw state.

## 21. Code access control and authorization are two different problems

A class unable to import from another module is a compile-time concern. A user not being allowed to place an order on an account is authorization.

Example:

```text
Module boundary
    -> Can Sales call Pricing API?

Authorization
    -> Can Actor A modify Order B?
```

Do not use package-private or Java module exports to solve business authorization. Conversely, do not use role checks to compensate for a broken dependency architecture.

Authorization can live in the application layer:

```java
public OrderResult cancel(
    Actor actor,
    OrderId orderId,
    CancellationReason reason
) {
    authorization.checkCanCancel(actor, orderId);
    Order order = orders.load(orderId);
    order.cancel(reason);
    orders.save(order);
    return OrderResult.from(order);
}
```

Technical boundaries and business boundaries work together, yet they do not replace each other.

## 22. Controlling APIs in a modular monolith

A modular monolith has the advantage that modules still run in the same process while maintaining boundaries like small services.

```text
+-------------------- Application --------------------+
|                                                     |
|  Sales      ---> Pricing API                       |
|    |                 |                              |
|    +----> Inventory API                             |
|                                                     |
+-----------------------------------------------------+
```

Do not let modules directly access each other's database repositories on the grounds that "they're in the same JVM so anything can call anything". If boundaries are preserved from the start, changing the transport later is easier.

## 23. Preparing for deployment extraction

A well-defined boundary can shift from a direct call to a remote call:

```text
Phase 1: modular monolith

Sales --> PricingGateway --> PricingApplicationService


Phase 2: separate deployment

Sales --> PricingGateway --> HTTP/gRPC --> PricingService
```

`PricingGateway` and the contract can keep a similar role. The changes live mainly in the adapter.

This does not mean every module should be designed as a microservice from day one. Simply keep ownership, contracts, and dependencies clear so deployment has more options.

## 24. The database must also be treated as a boundary

A module should not read tables owned by another module directly just because they share a database.

Wrong:

```text
Sales code --> pricing.price_list table
```

Better:

```text
Sales --> Pricing API --> Pricing persistence
```

If performance is needed for cross-module queries, create a clearly owned projection or read model. Optimizing queries should not accidentally transfer data ownership.

## 25. Shared kernel must be used intentionally

Some very stable values can be shared, yet a shared kernel is an architectural decision with a cost.

Example:

```text
shared-kernel
 ├── Currency
 ├── CountryCode
 └── TenantId
```

If `shared-kernel` starts containing `Order`, `Customer`, `Promotion`, and `Invoice`, it turns into a giant shared domain model. Then every bounded context is forced into the same language and lifecycle.

A component belongs in a shared kernel when:

- its semantics are genuinely identical across consumers;
- changes are jointly governed;
- consumers accept the same contract and lifecycle;
- the coupling cost is lower than the cost of duplicating the model.

If only a small value is needed, duplicating a value object can be preferable to introducing a large dependency.

## 26. API versioning is contract management

When multiple consumers depend on an API, contract changes must be evaluated for compatibility.

For example, adding a field to a response is usually less breaking than renaming or removing a field:

```java
public record PriceQuote(
    ProductId productId,
    Money total,
    String currency
) {}
```

If consumers already depend on `currency`, changing it into a `Currency` object can create migration costs.

API versioning should appear when genuine compatibility needs arise. Avoid creating `V1`, `V2`, `V3` for every minor change if the contract can evolve compatibly.

## 27. Consumer-driven contracts and boundaries

When a module has multiple consumers, the producer should know which parts of the API are actually used. Contract tests can verify important assumptions without exposing implementation details.

For example, a consumer needs:

```text
quote(productId, customerId)
 -> total
 -> currency
```

A contract test can verify the response still has those fields and semantics. The test should not check that Pricing uses `JpaPriceRepository` or any specific internal class.

Boundaries are well protected when tests verify contract behavior rather than implementation structure.

## 28. Where should API classes live?

A pragmatic structure:

```text
pricing/
├── api/
│   ├── PriceQuoteService.java
│   ├── PriceQuote.java
│   └── ProductId.java
├── application/
│   ├── PricingApplicationService.java
│   └── PricingCommandHandler.java
├── domain/
│   ├── PriceList.java
│   ├── DiscountPolicy.java
│   └── Money.java
└── infrastructure/
    ├── JpaPriceRepository.java
    └── PricingConfiguration.java
```

If `api` needs to import many classes from `domain`, the API risks pulling domain implementation outward. Check whether each type genuinely belongs to the contract or can be turned into a smaller DTO/value.

## 29. A complete example

Suppose Checkout needs to place an order and check inventory.

Inventory API:

```java
public record ReserveStock(
    ProductId productId,
    Quantity quantity,
    ReservationId reservationId
) {}

public record ReservationResult(
    ReservationId reservationId,
    boolean accepted
) {}

public interface InventoryApi {
    ReservationResult reserve(ReserveStock command);
}
```

Pricing API:

```java
public interface PricingApi {
    PriceQuote quote(ProductId productId, CustomerId customerId);
}
```

Checkout knows only two capabilities:

```java
public final class CheckoutService {
    private final PricingApi pricing;
    private final InventoryApi inventory;
    private final OrderRepository orders;

    public CheckoutService(
        PricingApi pricing,
        InventoryApi inventory,
        OrderRepository orders
    ) {
        this.pricing = pricing;
        this.inventory = inventory;
        this.orders = orders;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        PriceQuote quote = pricing.quote(
            command.productId(),
            command.customerId()
        );

        ReservationResult reservation = inventory.reserve(
            new ReserveStock(
                command.productId(),
                command.quantity(),
                command.reservationId()
            )
        );

        if (!reservation.accepted()) {
            return CheckoutResult.rejected("STOCK_UNAVAILABLE");
        }

        Order order = Order.place(
            command.orderId(),
            command.customerId(),
            quote.total()
        );
        orders.save(order);

        return CheckoutResult.accepted(order.id());
    }
}
```

Checkout does not know `StockItem`, `DiscountPolicy`, `PriceList`, or `JpaOrderEntity`. Each module retains its own model and invariants.

## 30. Cases requiring events instead of synchronous APIs

Suppose Notification only needs to know that an Order was placed. Checkout does not need a result from Notification to complete the order.

In that case, an event can be published:

```java
public record OrderPlaced(
    OrderId orderId,
    CustomerId customerId,
    Instant occurredAt
) {}
```

Flow:

```text
Order module
    |
    | OrderPlaced
    v
Event infrastructure
    |
    +----> Notification
    +----> Analytics
    +----> Loyalty
```

The producer does not need to know the consumers' implementations. This reduces runtime coupling, in exchange for having to handle eventual consistency, duplicate delivery, and failure handling.

If Checkout must immediately know whether Notification succeeded before returning a result, events do not automatically satisfy that requirement. A synchronous API or a workflow with explicit state may fit better.

## 31. Access control at Java packages and modules

Multiple visibility levels can be used:

```text
private
  -> owning class only

package-private
  -> package only

protected
  -> package and subclasses per Java rules

public
  -> referenceable if module/package allows
```

In a domain model, package-private is often useful to restrict constructors or helpers. For example:

```java
public final class Order {
    private final OrderId id;

    private Order(OrderId id) {
        this.id = id;
    }

    public static Order place(OrderId id) {
        // enforce creation invariant
        return new Order(id);
    }
}
```

Callers cannot arbitrarily invoke the constructor and create objects in states disallowed by the domain.

## 32. Constructor visibility is part of invariants

An Entity with a `public` constructor accepting every field can easily be created in an invalid state:

```java
public Order(
    OrderId id,
    OrderStatus status,
    Money total
) {
    // very easy to bypass invariants
}
```

Instead, use a factory or named constructor expressing behavior:

```java
public static Order place(
    OrderId id,
    CustomerId customerId,
    Money total
) {
    if (total.isNegative()) {
        throw new InvalidOrderTotalException();
    }
    return new Order(id, customerId, total, OrderStatus.PLACED);
}
```

Module boundaries begin with how objects are constructed. Do not open constructors solely to make serialization or tests easier if doing so weakens invariants.

## 33. When frameworks require reflection

Some ORM or serialization frameworks need specific constructor or member visibility. That is a technical reason, not a reason to turn domain APIs into public APIs.

Framework requirements can be isolated in the infrastructure package using adapters or appropriate module configuration. When the Java Module System is used, `opens` and `exports` have different meanings:

```java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.persistence to org.hibernate.orm.core;
}
```

`exports` allows other modules' code to access types; `opens` primarily supports reflective access. Do not `exports` the entire persistence package just because an ORM needs reflection.

## 34. Controlling dependencies with build conventions

If a project does not yet use the Java Module System, boundaries can still be created with build modules and architecture tests.

Example desired dependencies:

```text
checkout -> pricing-api
checkout -> inventory-api
pricing-api -> (no dependency on checkout)
inventory-api -> (no dependency on checkout)
```

An architecture test can check that one package does not access another package. The key idea is that rules must be enforced automatically, because boundaries documented only on paper will gradually break as code grows.

## 35. When an API begins to bloat

Common signs:

- an interface has dozens of methods spanning many different use cases;
- consumers must call multiple methods in a specific order;
- responses return Entities or objects holding too much state;
- an internal change forces many other modules to edit code;
- consumer modules know the producer's repository or table names;
- multiple consumers use completely disjoint parts of the same API.

The remedy is to revisit use cases and ownership. The API can be split into smaller capabilities:

```text
PricingApi
  -> PriceQuoteApi
  -> PromotionCheckApi
  -> PriceHistoryQuery
```

There is no need to split servers or repositories right away. Split contracts and responsibilities first.

## 36. When an API is too granular

An API can also be overly fragmented:

```text
getPrice()
getDiscount()
getPromotion()
getTax()
getCurrency()
```

The consumer must make five calls to perform one use case. This increases call-count coupling and easily creates inconsistent state.

If the business genuinely needs an aggregated decision, the API should express that capability:

```java
PriceQuote quote(ProductId productId, CustomerId customerId);
```

A good boundary does not mean the API with the fewest methods. It means a contract matched to the behavior the consumer needs.

## 37. Idempotency on cross-module commands

If module A sends a command to module B multiple times due to retries, B needs to know whether the command can repeat.

Example:

```java
public record ReserveStock(
    ReservationId reservationId,
    ProductId productId,
    Quantity quantity
) {}
```

`reservationId` can serve as an idempotency key if the domain allows. Inventory must ensure the same reservation does not decrement stock twice.

This is part of the contract when an API may run over a network or message broker. Even with direct calls in the same JVM, this issue can arise from retries in the application layer.

## 38. Timeouts and failures are also part of boundaries at deployment

When two modules are in the same process, a method call often feels "guaranteed". When deployment is split, dependencies gain additional failure modes:

```text
Sales -> Pricing
         |
         +-- timeout
         +-- unavailable
         +-- partial response
         +-- duplicate retry
```

That is no reason to turn every module into a distributed service. Still, if a boundary may eventually be split across processes, its contract should avoid relying on large object graphs and mutable state.

## 39. Transaction boundaries must follow ownership

A large transaction spanning multiple modules is usually a sign of strong coupling.

Example:

```text
Sales transaction
  ├── update Order
  ├── update Inventory tables
  └── update Pricing tables
```

If each module owns its own data and invariants, consider scoping transaction boundaries per owner, then using events or workflows to reach eventual consistency when the business permits.

Not every workflow must use eventual consistency. If the business requires an atomic decision within the same boundary, keep it inside the module owning the invariant instead of creating a distributed transaction just to mask a bad boundary.

## 40. An access matrix helps clarify boundaries

You can build a simple matrix:

| Consumer | Provider | Allowed API | Internal packages | Database |
|---|---|---|---|---|
| Sales | Pricing | `PricingApi` | No | No |
| Sales | Inventory | `InventoryApi` | No | No |
| Notification | Sales | `OrderPlaced` | No | No |
| Pricing | Catalog | `ProductCatalogApi` | No | No |
| Pricing | Pricing | Domain internals | Yes | Yes |

This matrix helps catch a new dependency before it turns into long-term coupling.

## 41. Process for designing a cross-module API

When one module needs data or a capability from another module, follow these steps:

1. Write down the use case the consumer is executing.
2. Identify which domain owns the decision or behavior.
3. Identify the module owning the related invariants.
4. Define the minimal capability the consumer needs.
5. Design commands/queries/results without exposing internal models.
6. Choose synchronous call, query, event, or adapter based on consistency needs.
7. Restrict package exports and build dependencies.
8. Write architecture/contract tests for critical boundaries.
9. Verify dependencies do not create cycles or shared mutable state.
10. Confirm the API implementation can change without requiring consumer changes.

## 42. Example refactoring from a bad boundary to a good boundary

### Before

```java
public CheckoutResult checkout(OrderJpaEntity order) {
    PriceListEntity prices = priceRepository.find(...);
    StockEntity stock = inventoryRepository.find(...);

    if (stock.available() < order.quantity()) {
        return CheckoutResult.rejected();
    }

    // calculate price, update stock, update order directly
}
```

Checkout owns the data and rules of three modules.

### After

```java
PriceQuote quote = pricing.quote(
    command.productId(),
    command.customerId()
);

ReservationResult reservation = inventory.reserve(
    new ReserveStock(
        command.productId(),
        command.quantity(),
        command.reservationId()
    )
);
```

Checkout orchestrates the use case; Pricing owns pricing logic; Inventory owns stock invariants; Order owns the Order lifecycle.

## 43. Anti-patterns to recognize

### God API

A single interface representing an entire module with dozens of methods. Consumers only need a small slice yet must depend on the entire contract.

### Leaky domain model

Consumers receive an Entity/Aggregate and begin manipulating its state directly.

### Shared persistence

Multiple modules directly read and write each other's tables.

### Shared mutable DTO

An object created in module A is mutated directly by module B.

### Public-by-default

Every class is `public` for "convenience", rendering boundaries meaningless.

### Remote-shaped local API

Every call in a modular monolith is designed like HTTP even with no remote requirement, making the model awkward and adding unnecessary ceremony.

### Event as escape hatch

Using events solely to avoid a synchronous dependency when the use case needs an immediate result.

### Bloated shared kernel

Pushing more and more domain objects into a shared package to avoid mapping.

## 44. Review checklist for inter-module APIs

Before merging a new dependency, ask:

- Which capability does the consumer need?
- Which module owns the related invariants?
- Can the API express a capability instead of raw data?
- Do any internal Entities/Aggregates/ORM models leak across the boundary?
- Are any mutable objects being shared?
- Can the consumer depend on internal packages?
- Are Java `exports` opened too broadly?
- Do build dependencies create a cycle?
- Is the provider's database accessed directly by the consumer?
- Does the API introduce a new shared kernel without clear justification?
- Should synchronous calls, queries, or events be used?
- If retried, does the command need idempotency?
- If deployment is split, will the contract still make sense?
- Is actor authorization being confused with module visibility?
- Do tests verify the contract or lock onto the implementation?

## 45. DDD boundary design checklist

A healthy boundary usually has the following characteristics:

| Criterion | Verification question |
|---|---|
| Ownership | Who owns the invariants? |
| Language | Which context's terminology does the contract use? |
| API size | Does the consumer receive only the data it needs? |
| Encapsulation | Are internal models hidden? |
| Dependency | Are dependencies unidirectional? |
| Visibility | Are packages/modules minimally exported? |
| Persistence | Does the consumer access the provider's storage? |
| Consistency | Is the call synchronous or eventual, and why? |
| Failure | Where are retries, timeouts, and duplicates handled? |
| Evolution | Can the implementation change with minimal consumer impact? |
| Deployment | Can the boundary split into a separate process if needed? |
| Security | Does authorization live in the right layer? |

## 46. Summary diagram

```mermaid
flowchart LR
    C[Consumer module] --> A[Public API / Contract]
    A --> P[Provider application layer]
    P --> D[Provider domain]
    D --> I[Provider infrastructure]

    C -. no access .-> D
    C -. no access .-> I
    C -. no access .-> DB[(Provider database)]
```

This diagram expresses one principle: the consumer knows the provider's capability; the provider keeps models, persistence, and invariants inside its boundary.

## 47. Self-check exercises

### Exercise 1: finding a leaked boundary

Given the structure:

```text
sales
 └── CheckoutService
      └── pricing.domain.DiscountPolicy
```

Identify which module owns the discount rule and propose an API for Sales to request the final price.

Expected answer: DiscountPolicy belongs to Pricing; Sales calls a contract like `PricingApi.quote(...)` or an equivalent capability. Sales should not instantiate or modify DiscountPolicy.

### Exercise 2: package visibility

Given:

```java
public final class JpaPriceRepository {
    // persistence implementation
}
```

Explain why changing it to package-private is only part of the solution.

Answer: you also need to place the class in an implementation package, avoid exporting that package, and provide a suitable abstraction/API. Visibility of a single class cannot design an entire module boundary on its own.

### Exercise 3: event or call?

Notification only needs to send an email after an Order is placed and does not affect the checkout outcome. Inventory needs to confirm stock availability before an Order is confirmed.

A sensible design is for Order/Checkout to use a synchronous capability with Inventory, while Notification consumes an `OrderPlaced` event.

### Exercise 4: database boundary

Sales needs `available_units` from Inventory to display on a screen. Should it read `inventory.stock` directly?

No, if that table is under Inventory's ownership. Use a clearly designed query API, projection, or read model instead.

## 48. Conclusion

Controlling internal APIs and access between modules is how domain boundaries become boundaries that code can enforce. A module should expose the capabilities and contracts consumers need, keeping Entities, Aggregates, policies, repositories, and persistence details within its ownership.

Package-private, `module-info.java`, build dependencies, architecture tests, and deployment boundaries are technical tools supporting that goal. They are valuable when guided by business ownership: where invariants reside, which context owns which terminology, and which capability a use case requires.

When boundaries are clearly designed, a modular monolith can keep modules independent within the same process while preserving an evolution path toward separate deployments if the need arises. Most importantly, consumers depend on stable behaviors and contracts, while producers remain free to change internal models and implementations without propagating coupling.
