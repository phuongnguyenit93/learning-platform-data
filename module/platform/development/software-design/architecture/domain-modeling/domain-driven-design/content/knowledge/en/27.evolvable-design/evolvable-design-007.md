# High-Cohesion Modules and Explicit Dependency Boundaries

An evolvable software system requires more than well-written classes. It must also be divided into modules with clear responsibilities, where internal components serve a unified purpose and dependencies pass through controlled contracts. When a business change affects only one relevant area, the development team can understand, modify, and test that area without tracing an unpredictable web of dependencies.

Two key properties of modular design are **high cohesion** and **low, explicit coupling**. High cohesion means the components inside a module contribute together toward a meaningful responsibility or business capability. Explicit coupling means a module relies only on necessary contracts, knows clearly who owns data and rules, and never reaches arbitrarily into another module's internal details.

In Domain-Driven Design (DDD), identifying modules starts from domain understanding, bounded contexts, and model ownership. Packages, namespaces, libraries, or programming-language modules are ways to realize those boundaries. This lesson explains how to recognize cohesion, evaluate coupling, organize modules around business capabilities, design dependency direction, control internal APIs, and write architecture tests so the system can evolve safely.

## 1. What is a module?

A module is a unit of software organization with defined responsibilities and boundaries. Depending on scale, it can be:

- A package or namespace in a codebase.
- An internal library with its own API.
- A build-system module in Maven or Gradle.
- A Java Platform Module System (JPMS) module.
- An independently deployed service.
- A group of packages jointly owning a business capability.

These levels are not synonymous. One bounded context may span multiple packages and deployment modules; one service may contain multiple internal modules; a package does not automatically become a bounded context simply by having a separate name.

What matters is that a module can answer:

- Which capability or rules is it responsible for?
- Which data and models fall under its ownership?
- Which contracts does it expose externally?
- Which modules does it depend on, and why?
- Which details must remain hidden?

If these questions cannot be answered, the boundary may merely be directory organization rather than a real design boundary.

## 2. High Cohesion

**Cohesion** describes how closely the elements inside a module relate and collaborate to fulfill a meaningful purpose. A highly cohesive module focuses on a tight cluster of responsibilities that typically change together for the same business reason.

For example, an `Inventory` module may own:

- Available stock rules.
- Reservations and reservation releases.
- Stock quantity adjustments.
- Availability checks for reservation requests.
- Inventory repositories and domain events.

These elements work together to serve the inventory management capability. They share business reasons to change together and require understanding the same model.

Conversely, if the `Inventory` module also holds email-sending logic, customer loyalty point calculation, invoice generation, and user account management simply because those classes are invoked during order placement, cohesion is low. They belong to distinct responsibilities with different cadences of change.

### 2.1. Signs of high cohesion

- The module name expresses a business capability or concept.
- Internal classes contribute together to a cohesive group of use cases or rules.
- Data is owned in one authoritative place.
- Changing a rule generally requires editing only one related area.
- The module's public API is small and semantically clear.
- Readers can understand the module's purpose without knowing the entire system.

### 2.2. Cohesion does not mean a single class or function

A module can contain many kinds of components: Aggregates, Value Objects, Repositories, Domain Services, Application Services, adapters, and tests. They still achieve high cohesion when they serve the same capability under unified ownership.

For example, the `Order` Aggregate, `OrderRepository`, `SubmitOrderHandler`, and `OrderSubmitted` event play different technical roles yet belong together in the Sales/Ordering module because they collaborate to execute and enforce ordering rules.

### 2.3. Cohesion is judged by reasons to change

A practical way to evaluate a boundary is to ask: "Do these components normally change for the same business requirement?" If two groups of code change due to different business decisions, they likely belong in separate modules.

Do not base boundaries solely on call frequency or sharing a database table. Technical links can shift; business responsibility and ownership provide a firmer foundation.

## 3. Low Coupling — reducing unnecessary dependencies

**Coupling** is the degree to which one module depends on the structure, behavior, or decisions of another module. A change in module A can force module B to be edited, retested, or deployed simultaneously if B depends too deeply on A.

Coupling cannot and should not be eliminated entirely. Modules in a system must collaborate. The goal is to keep dependencies to what is necessary, route them through stable contracts, and prevent one module from knowing too much about another's internals.

Examples of high coupling:

- Sales directly queries the `inventory_stock` table to calculate available quantity.
- Sales imports Inventory's internal JPA Entity and modifies its fields.
- A module invokes private implementations via reflection.
- Multiple modules write to the same table without a clear owner.
- Modules A and B import each other's internal packages bilaterally.

Examples of controlled coupling:

- Sales sends a `ReserveStock` command through Inventory's API.
- Inventory returns a `ReservationId` and business outcome.
- Sales stores a reference to the reservation without owning stock quantities.
- Inventory can alter its internal storage without forcing Sales to change, provided the contract holds.

## 4. High cohesion and low coupling reinforce each other

These two properties should be evaluated together. Packing all code into one giant module might reduce inter-module coupling because only one module exists, yet cohesion plummets and responsibilities tangle. Turning every single class into a module makes individual modules look simple while exploding dependency counts and coordination overhead.

The goal is neither the maximum nor minimum number of modules. The goal is finding boundaries with tight business relatedness inside and minimal external contracts outside.

| Design | Cohesion | Coupling | Common consequence |
|---|---|---|---|
| One module for all capabilities | Low | Few explicit boundaries, wide internal dependencies | Changes are hard to isolate |
| Every class is a module | Hard to form meaningful responsibility groups | High due to many fine-grained links | Excessive coordination and configuration |
| Modules by business capability | Higher | Controllable through contracts | Clear ownership and easier changes |
| Modules split by global technical layers | Split across responsibilities | Wide cross-layer dependencies | A single use case's rules scatter across places |

## 5. Start modularization from the domain and bounded contexts

DDD provides a foundation for identifying areas of responsibility: subdomains, bounded contexts, and context maps. These concepts clarify where distinct models and languages exist, who owns rules, and how teams collaborate.

For example, a commerce system might have:

- **Sales:** manages orders, confirmation, cancellation, and sales policies.
- **Inventory:** manages stock, reservations, and quantity adjustments.
- **Payment:** manages transactions, authorization, capture, and refunds.
- **Fulfillment:** manages packing, shipments, and carrier handover.
- **Customer:** manages customer profiles and relationships.

Each area can become a module or group of modules. Boundaries should reflect distinct language and rules, not merely table names or API groupings.

### 5.1. Bounded Contexts and modules need not be strictly one-to-one

A bounded context is a model/language boundary. A module is a code organization mechanism. In a modular monolith, one bounded context may be implemented as one major module containing several packages. In a distributed system, one bounded context may span multiple deployment components for operational reasons while keeping model ownership clear.

Conversely, a technical module like `shared-kernel` can be used across contexts, yet it must remain very small and hold only genuinely shared concepts. If it becomes the home for every Entity, DTO, and helper, contexts get locked into an ill-fitting common model.

### 5.2. Context Maps guide dependency direction

A Context Map describes relationships between bounded contexts—such as Customer-Supplier, Conformist, Anti-Corruption Layer, or Open Host Service. These relationships help determine appropriate contracts and dependency direction.

For instance, Sales needs stock reservation outcomes from Inventory. Sales depends on the contract published by Inventory, never on Inventory's internal persistence classes. If Inventory's terminology differs from Sales's model, Sales can use an Anti-Corruption Layer to translate.

## 6. Organizing modules by business capability

A common approach places code by feature/capability or bounded context instead of grouping all classes of the same technical kind into global packages.

Example of global-layer structure:

```text
src/main/java/
  com/example/
    controllers/
      OrderController.java
      StockController.java
    services/
      OrderService.java
      StockService.java
    repositories/
      OrderRepository.java
      StockRepository.java
    entities/
      OrderEntity.java
      StockEntity.java
```

With this layout, modifying an ordering use case can touch many shared packages. The `services` package easily turns into a grab bag of logic from unrelated domains.

Capability-oriented structure:

```text
src/main/java/
  com/example/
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
```

Each area exposes the components needed for its capability. Developers working on a use case can start in the owning module and follow its declared dependencies.

### 6.1. Do not turn package layout into a rigid formula

Packaging by capability is an option, not a mandatory rule for every system. Small modules may not need separate `api`, `application`, `domain`, and `infrastructure` subpackages. Complex domains may need additional internal packages per capability.

What matters is enforcing the boundary. If `sales` still freely imports any class inside `inventory.infrastructure`, directory layout alone has not created real module independence.

## 7. Designing small, stable public APIs

Each module should expose precisely the operations and data types consumers need. Remaining classes should stay internal.

Example public API for Inventory:

```java
public interface InventoryService {
    ReservationResult reserve(ReserveStockCommand command);
    void release(ReleaseReservationCommand command);
}

public record ReserveStockCommand(
        String orderReference,
        String sku,
        int quantity,
        String locationId
) {}

public record ReservationResult(
        String reservationId,
        ReservationStatus status
) {
    public boolean accepted() {
        return status == ReservationStatus.ACCEPTED;
    }
}

public enum ReservationStatus {
    ACCEPTED,
    REJECTED
}
```

Consumers know how to request a reservation and inspect the result. They do not need to know whether Inventory uses JPA, SQL, caching, or how its internal Aggregates are structured.

### 7.1. A module API is a contract, not a mirror of the entire domain model

Do not make every internal Entity, Repository, and Value Object public simply so other modules can call them. Public APIs should reflect integration needs, not expose implementation structures.

Poor example:

```java
public interface InventoryRepository {
    StockJpaEntity findBySku(String sku);
    void save(StockJpaEntity entity);
}
```

Consumers now depend on Inventory's JPA Entity and storage schema. If the schema or ORM changes, consumers may break even when reservation semantics have not changed.

It is better to expose domain-meaningful command/query contracts while keeping Repositories private to the module that owns the Aggregate.

### 7.2. Distinguish in-process APIs from remote integration APIs

A Java interface within the same process can act as an internal public contract. Once a module is extracted into a separate service, the contract requires schemas, versioning, serialization, error semantics, and compatibility rules. Do not mistake a Java interface for a complete distributed API.

## 8. Dependency direction must be explicit

A module needs to know the contracts it uses. Dependency direction should be chosen deliberately so implementation details do not leak back into the domain.

A common arrangement:

```mermaid
flowchart TD
    API[Inbound Adapter / Controller] --> APP[Application Use Case]
    APP --> DOMAIN[Domain Model]
    APP --> PORT[Outbound Port]
    ADAPTER[Infrastructure Adapter] --> PORT
    ADAPTER --> DB[(Database / External System)]
```

The application layer orchestrates use cases and invokes required ports. Infrastructure adapters implement ports. The domain model does not depend on frameworks or databases simply to access data.

### 8.1. Dependency Inversion

The Dependency Inversion Principle (DIP) encourages keeping high-level policies independent of low-level details. Both should depend on meaningful abstractions.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Application/domain-facing code uses this interface. A JPA or SQL adapter implements it in infrastructure. Database details can evolve without forcing Aggregates to know about ORM mechanics.

### 8.2. Do not create abstractions just to flip arrows

Interfaces without business meaning, created merely to wrap a single class without establishing a real boundary or substitution need, add unnecessary complexity. Abstractions should express a stable role or contract, not serve as an end in themselves.

## 9. Avoiding dependency cycles

A dependency cycle occurs when A depends on B and B depends back on A, either directly or through a chain of modules.

```mermaid
flowchart LR
    A[Sales Module] --> B[Inventory Module]
    B --> C[Shared Workflow Module]
    C --> A
```

Cycles complicate initialization, builds, testing, and independent evolution. They also usually signal poorly divided responsibilities or a contract placed on the wrong side.

### 9.1. How to break cycles

- Place a semantically stable abstraction on the provider or consumer side as appropriate.
- Create a small contract module containing only genuinely shared DTOs or ports.
- Use events to announce facts that occurred instead of direct callbacks.
- Use an application/process manager to coordinate when a single use case spans two modules.
- Extract genuinely shared responsibilities into a third module with clear ownership.

Do not create a `common` or `shared` package and dump everything inside. If that new module depends on both A and B, the cycle may simply be obscured rather than resolved.

### 9.2. Events are not a cure-all for every cycle

Events fit when consumers react to something that already happened and can process later. If the caller needs an immediate decision, asynchronous events may not satisfy the use case. Choose synchronous contracts or split the use case to match actual business commitments.

## 10. Distinguishing compile-time, runtime, and data dependencies

A module diagram reveals only part of coupling. Inspect all forms of dependency:

| Dependency type | Example | Control question |
|---|---|---|
| Compile-time | `import com.example.inventory.StockEntity` | Are consumers importing internal classes of another module? |
| Runtime | Sales calls Inventory via HTTP | What happens when the provider is slow or unavailable? |
| Data/schema | Sales queries Inventory tables directly | Who owns the schema and migrations? |
| Deployment | Two modules must always release together | Do they actually need independent deployment? |
| Semantic | Same word "Customer" with different meanings | Are two contexts accidentally sharing one model? |
| Temporal | Consumer expects an event right after producer commits | Are latency and ordering clearly defined? |

A system can have minimal compile-time dependencies yet massive data coupling if multiple modules write to the same schema. Conversely, two services may share no database yet remain tightly coupled if their contracts constantly change together.

## 11. Data ownership is part of module boundaries

High-cohesion modules own the data they are responsible for protecting. Other modules should not modify that data directly.

For example:

- Inventory owns `StockItem` and `Reservation`.
- Sales owns `Order` and `OrderLine`.
- Payment owns `PaymentAttempt` and `Refund`.

Sales can store a `ReservationId` or reference a reservation outcome. It does not edit `reserved_quantity` directly in Inventory's tables.

### 11.1. Sharing a database does not mean sharing ownership

A modular monolith can use a single physical database while still separating table ownership and write privileges. Other modules can read via published query APIs or appropriate read models, rather than treating internal schemas as implicit contracts.

### 11.2. Database schemas and migrations

If each module owns a schema or set of tables, clarify who authors migrations, who holds write permissions, and how consumers read data. Renaming an internal column should not break other modules if no public contract depends on that column.

## 12. Anti-Corruption Layers protect the consumer's model

When a module integrates with a system that uses a different language or model, an Anti-Corruption Layer (ACL) translates external data into the internal model. An ACL prevents external concepts, statuses, or structures from leaking into the domain model.

For example, a Payment Provider returns status:

```json
{
  "transaction_state": "CAPTURED_OK",
  "provider_ref": "PX-77821"
}
```

The Payment Context can map this to a domain type:

```java
public enum PaymentStatus {
    AUTHORIZED,
    CAPTURED,
    DECLINED,
    REFUNDED,
    UNKNOWN
}
```

Consumers work with `PaymentStatus.CAPTURED` instead of depending directly on the provider's `"CAPTURED_OK"` string. When the provider alters its contract, the adapter/ACL absorbs most of the impact.

An ACL is not a mindless 1-to-1 field mapper. It handles semantic translation, differing states, units, error codes, and meaningful rules.

## 13. Avoiding oversized Shared Models

A `common-domain` library can be helpful if it holds genuinely shared, stable concepts carrying identical meaning across contexts. However, if it accumulates `Customer`, `Order`, `Address`, `Status`, `Repository`, and DTOs from every module, contexts become forced into a shared model.

A shared name does not guarantee shared semantics. `Customer` in Sales may be the buyer; `Customer` in Billing may be the invoicing entity; `Customer` in Support may be an account contact. They may share an identifier or reference attributes without sharing a single Aggregate.

### 13.1. When does a Shared Kernel fit?

A Shared Kernel is a small portion of a model deliberately shared by two contexts. It requires:

- Small scope.
- Explicit ownership and change process.
- Identical semantics across participating contexts.
- Managed contracts and versioning.
- Compatibility testing for consumers.

If teams cannot coordinate changes closely, a shared kernel can introduce greater organizational and technical coupling than benefit.

## 14. Designing Java packages to protect boundaries

In Java, packages and visibility modifiers are the first line of defense for encapsulating internal details.

For example:

```text
com.example.inventory
  api
    InventoryService.java
    ReserveStockCommand.java
    ReservationResult.java
  application
    ReserveStockHandler.java
  domain
    StockItem.java
    Reservation.java
    StockPolicy.java
  infrastructure
    JpaStockItemRepository.java
    StockItemEntity.java
```

Consumers only need to depend on `com.example.inventory.api`. Domain and infrastructure classes can stay package-private or unexported across modules according to the chosen structure.

### 14.1. Package-private enforces internal encapsulation

By default in Java, classes or members without access modifiers are accessible only within the same package. This is useful for hiding implementations:

```java
public interface InventoryService {
    ReservationResult reserve(ReserveStockCommand command);
}

final class DefaultInventoryService implements InventoryService {
    // Implementation accessible only within the package.
}
```

Do not mark every class `public`. The larger the public surface, the more becomes an implicit contract the module may have to maintain.

### 14.2. Selective JPMS exports

If using the Java Platform Module System, `module-info.java` can export API packages while keeping implementation packages unexported:

```java
module com.example.inventory {
    exports com.example.inventory.api;
}
```

This is an illustrative example. JPMS has specific rules regarding `requires`, `exports`, `opens`, and reflection. Using JPMS does not automatically create bounded contexts; it merely enforces module boundaries at compile and runtime.

### 14.3. Do not let frameworks dictate domain boundaries

Packages should not be organized solely because Spring expects controllers, services, and repositories. Let business capabilities shape modules, then organize internal layers as needed. Frameworks are implementation details, not the primary vocabulary for ownership.

## 15. Example dependency direction between Sales and Inventory

Sales needs to reserve stock, while Inventory owns stock rules. You can define a contract at Inventory's boundary:

```java
package com.example.inventory.api;

public interface InventoryOperations {
    ReservationResult reserve(ReserveStockCommand command);
}
```

Sales's application handler depends on that contract:

```java
package com.example.sales.application;

public final class SubmitOrderHandler {
    private final OrderRepository orders;
    private final InventoryOperations inventory;

    public SubmitOrderHandler(
            OrderRepository orders,
            InventoryOperations inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    public void handle(SubmitOrderCommand command) {
        Order order = orders.get(command.orderId());
        ReservationResult result = inventory.reserve(
                ReserveStockCommand.from(order));

        if (!result.accepted()) {
            throw new StockReservationRejectedException(order.id());
        }

        order.markSubmitted(result.reservationId());
        orders.save(order);
    }
}
```

This example shows an in-process dependency. If Inventory runs as a remote service, the implementation of `InventoryOperations` can be an HTTP/gRPC adapter. That introduces timeout handling, idempotency, unknown outcomes, and transaction boundary considerations. Sales must not assume a remote call participates in its local database transaction.

### 15.1. Contracts should remain semantically stable

If Inventory switches stock storage from a relational table to an event-sourced store, the `reserve` contract can remain unchanged. Consumers do not need to know. If reservation policy semantics change, the contract may require versioning or new fields; that change must be managed because it impacts consumers.

## 16. Dependency Injection enables swapping implementations

Dependency Injection (DI) supplies implementations to a module via constructors or a composition root. Consumers depend on meaningful abstractions while the application wires concrete implementations.

```java
public final class ReserveStockHandler {
    private final StockRepository repository;

    public ReserveStockHandler(StockRepository repository) {
        this.repository = repository;
    }
}
```

In production, the composition root provides `JpaStockRepository`. In tests, it can provide an in-memory repository or appropriate fake.

DI does not automatically produce low coupling. If interfaces expose too many details or sit in the wrong module, consumers remain coupled to an unstable model. Abstraction quality and ownership placement matter far more than which DI framework is used.

## 17. Avoiding God Modules and Shared Utilities

A `CoreModule`, `CommonModule`, or `UtilsModule` easily turns into a dumping ground for anything teams do not know where to put. Once many modules depend on it, a tiny edit can affect the entire system.

Warning signs to review:

- A module contains hundreds of classes serving no unified purpose.
- Package names are merely `common`, `misc`, `helpers`, or `manager`.
- Many modules import domain classes from a shared module.
- Every change requires releasing the shared module first.
- The shared module holds business rules belonging to multiple bounded contexts.

Not every utility needs its own module. Pure, technical, genuinely cross-cutting helpers can live in a small library. Business rules, however, belong in the context that owns them—even when two contexts happen to have similar-looking rules.

## 18. Measuring and spotting coupling

No single number determines module quality. Combine code reviews, dependency graphs, and selective metrics:

- **Afferent coupling (Ca):** number of external modules depending on this module.
- **Efferent coupling (Ce):** number of modules this module depends on.
- **Instability (I):** typically calculated as `Ce / (Ca + Ce)` when the denominator is non-zero.
- **Cycle count:** number of cycles in the dependency graph.
- **Public API size:** count of exported types/members.
- **Change coupling:** number of modules frequently modified together across commits or pull requests.

These metrics are signals, not absolute scores. A foundational domain module with many consumers (high Ca) can be highly stable with few outbound dependencies. An edge adapter may depend on several abstractions (high Ce) without indicating flawed design.

### 18.1. Useful review questions

- When this rule changes, which modules genuinely need to change?
- Do consumers import internal classes or access the provider's database?
- Do contracts expose framework or persistence types?
- Are there direct or indirect dependency cycles?
- Does any module act purely as a pass-through without owning a responsibility?
- Do changes force multiple teams to release simultaneously?
- Do names and APIs express the domain owner's language?

## 19. Testing architectural boundaries

Unit tests verify behavior inside a module, but do not automatically prove modules respect boundaries. You can add architecture tests to catch invalid dependencies.

### 19.1. Checking package dependencies

With ArchUnit, an illustrative rule looks like:

```java
@AnalyzeClasses(packages = "com.example")
class ModuleBoundaryTest {

    @ArchTest
    static final ArchRule salesMustNotDependOnInventoryInfrastructure =
            noClasses()
                    .that().resideInAPackage("..sales..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..inventory.infrastructure..");
}
```

This rule prevents Sales from depending directly on Inventory's infrastructure package. Additional rules can catch dependency cycles, access to internal packages, or forbidden layer dependencies.

### 19.2. Contract tests

When modules communicate over APIs or message schemas, contract tests verify that the provider still satisfies the contracts consumers rely on. They catch breaking changes before integration or deployment.

### 19.3. Integration tests at boundaries

Test adapters and module APIs to verify mapping, transactions, serialization, errors, and timeouts. Do not mock every dependency in all tests; certain defects appear only when contracts and infrastructure actually interact.

## 20. Evolving boundaries as business understanding changes

Module boundaries are not immutable decisions. As the business evolves, the team may discover two modules should merge, one module should split, or ownership has shifted to another context.

Signs it is time to re-evaluate structure:

- Two modules always change together for the same business rule.
- One module makes chatty back-and-forth calls to another to finish a small behavior.
- Consumers demand internal data because contracts no longer match use cases.
- One module accumulates multiple unrelated reasons to change.
- Dependency cycles emerge after repeated feature additions.
- A new bounded context emerges with its own language and rules.

### 20.1. Splitting a module safely

A safe process can include:

1. Identify the capability and data shifting ownership.
2. Define the API/event contract between the old and new modules.
3. Create the new module and migrate code incrementally.
4. Switch call sites over to the new contract.
5. Add architecture tests to enforce the boundary.
6. Migrate data write ownership and schemas according to plan.
7. Remove old internal access paths once all consumers have migrated.

Do not simply move files while leaving cross-module imports intact. That changes directory structure without reducing coupling.

### 20.2. Merging modules when a boundary adds no value

If two small modules are always developed, deployed, and tested together, they may not yet justify separate boundaries. Merging can reduce ceremony and contract maintenance overhead. Still, preserve meaningful internal packages or APIs if they help organize responsibilities.

## 21. Modular Monoliths and Microservices

High cohesion and explicit dependencies help both modular monoliths and microservices.

A **modular monolith** keeps modules inside a single process or deployment unit. It enables fast in-process communication, convenient local transactions, and lower operational overhead. However, if modules reach arbitrarily into one another's internals, the monolith degrades into a tangled mass that is hard to split.

**Microservices** deploy parts independently over a network. They sharpen runtime and ownership boundaries, at the cost of timeouts, retries, eventual consistency, observability, deployment, and operational complexity.

A well-bounded modular monolith often provides a solid foundation when evaluating whether to extract a service for concrete reasons. You do not need to split into microservices merely to prove modules are independent.

## 22. Module design checklist

- [ ] Every module has a clear business or technical purpose.
- [ ] Internal components exhibit high cohesion and serve one group of responsibilities.
- [ ] Ownership of Aggregates, data, and rules is explicitly defined.
- [ ] Public APIs are small, stable, and speak the module's language.
- [ ] Consumers do not depend on persistence classes or internal implementations.
- [ ] Dependency directions are defined and cycle-free.
- [ ] Abstractions sit at meaningful boundaries rather than existing solely to satisfy patterns.
- [ ] Synchronous/asynchronous contracts cover timeouts, errors, versioning, and idempotency as needed.
- [ ] Shared Kernel / common modules are small with clear change governance.
- [ ] ACLs are used when external models differ from internal language.
- [ ] Package visibility or JPMS enforces encapsulation where appropriate.
- [ ] Database schemas have clear owners and consumers do not write directly to other modules' data.
- [ ] Architecture tests prevent invalid dependencies.
- [ ] Contract/integration tests protect module interfaces.
- [ ] Criteria exist for splitting or merging modules as the domain evolves.

## 23. Connecting to other DDD concepts

Bounded Contexts define model and language boundaries; Context Maps describe relationships and how contexts collaborate. Modules implement part of those boundaries in code. Aggregates and Repositories protect data ownership inside a context; Domain Events and Published Languages announce meaningful changes; Anti-Corruption Layers shield internal models from external contracts.

High cohesion keeps components sharing a responsibility close together so changes stay controlled. Explicit dependencies ensure consumers know only necessary contracts while providers retain freedom to change implementations. Combined with architectural tests and boundary-evolution practices, modules become units that can be understood, tested, and modified far more independently.

Good modular design is not measured by package count or interface count. It shows in each module having an explainable responsibility, clear rule ownership, and dependencies restricted to essential contracts. That is the foundation for letting a DDD system keep growing without turning every change into a codebase-wide rewrite.
