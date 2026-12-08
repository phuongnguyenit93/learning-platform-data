# Organizing Packages by Context and Business Capability

In Domain-Driven Design (DDD), package organization should help readers see which business capabilities the software models, which bounded context each model belongs to, and which component owns the rules. If source code is divided only into generic technical packages such as `controller`, `service`, `repository`, and `entity`, concepts from multiple business areas easily mix together. A small change may require navigating many directories while responsibility boundaries remain unclear.

Organizing packages by **bounded context** and **business capability** aligns source-code structure with how the business operates. Each area of the codebase represents a capability or business model with clear responsibilities; inside it, the team can further divide into domain, application, infrastructure, and interface layers. This organization is especially suited to a modular monolith, where multiple business modules run inside one application yet must keep independent boundaries.

This lesson covers the relationships among domain, subdomain, bounded context, business capability, and package; ways to organize source code; dependency rules; Java examples; boundary enforcement; and a refactoring roadmap.

## 1. Why Does Package Structure Have Architectural Significance?

Packages are not just folders for grouping files with similar names. Package structure affects how the development team searches, understands responsibilities, controls dependencies, and modifies the system.

A good package structure helps:

- Reveal the primary business capabilities of the application.
- Show which models and rules belong to which bounded context.
- Keep implementation details close to where they are used.
- Restrict direct access to the internal structures of other modules.
- Clarify dependency directions among domain, application, and infrastructure.
- Support testing, deploying, and changing individual parts with predictable blast radius.

Conversely, a structure reflecting only technology categories often produces packages with too many responsibilities. For example, all controllers sit in one package and all repositories sit in another. To understand the ordering capability, a developer must search across multiple folders and mentally assemble related classes. Over time, generic technical packages become dumping grounds for unrelated business areas.

## 2. Distinguishing Concepts Before Choosing a Structure

Several DDD concepts are related but not synonymous. Distinguish them to avoid mechanically turning a business diagram into a package tree.

| Concept | Meaning | Impact on Source-Code Organization |
|---|---|---|
| Domain | Field of operation and business knowledge of the organization | Defines the overall scope supported by the application |
| Subdomain | A part of the business with relatively distinct goals and knowledge | Suggests major capabilities that need to be identified |
| Business capability | An ability the organization needs in order to create or deliver value | Can serve as an axis for grouping business modules |
| Bounded context | Boundary within which a model and language have consistent meaning | A primary candidate for defining module or package boundaries |
| Package | Mechanism for organizing and encapsulating source code | Expresses responsibility structure and access rights at the code level |
| Module | Organizational unit with boundaries and dependency contracts | Can be enforced via packages, build modules, or JPMS |
| Deployable/service | Unit that is deployed and operated | May contain one or more modules depending on architecture |

A business capability describes what the organization needs to be able to do, such as order management, inventory management, or payment processing. A subdomain describes a slice of domain knowledge. A bounded context defines the boundary of validity for a model. Packages are the source-code structure chosen to realize those boundaries.

Do not assume a mandatory one-to-one mapping among subdomain, bounded context, package, build module, and microservice. One bounded context can be implemented with multiple internal packages or modules. One application can contain multiple bounded contexts. Deciding to split into separate deployables also depends on deployment, operational, scaling, and team autonomy needs.

## 3. Limitations of Organizing Purely by Technical Layers

A common structure in small applications is:

```text
com.example.shop
├── controller
├── service
├── repository
├── entity
├── dto
└── config
```

This reveals class types but not which business capability they serve. As the application grows, packages can simultaneously contain classes from sales, inventory, payments, and customer support.

For example, `OrderController`, `InventoryController`, and `PaymentController` sit in the same `controller` package; `OrderService`, `InventoryService`, and `PaymentService` sit in the same `service` package. An order change may require looking across many packages and easily leads to one service directly calling another business area's repository.

Common consequences:

- Difficulty determining which module owns a rule.
- Classes serving the same use case are scattered.
- `common`, `util`, or `service` packages bloat and become arbitrary sharing spots.
- Models like `Customer`, `Order`, or `Product` are shared even though each business area gives them different meanings.
- Circular dependencies emerge between services or packages.
- Organizing development teams by business capability is harder because code does not reflect ownership.

Organizing by technical layers can still fit very small applications or standalone technical components. Problems arise when it becomes the primary organizing axis for a system with multiple business capabilities and models.

## 4. Organizing Packages by Business Capability

Instead of grouping all classes of the same technical kind in one place, group source code by the capabilities the business needs to perform. For example:

```text
com.example.shop
├── sales
├── inventory
├── payment
├── fulfillment
├── customer_support
└── identity
```

Each area represents a capability. To understand the sales flow, a reader starts in `sales`; to understand stock reservation and available quantities, they look in `inventory`.

### 4.1. Advantages of Grouping by Capability

- **Higher cohesion:** classes serving the same business area sit close together.
- **Easier discovery:** package names describe business purpose rather than just class kinds.
- **Reduced cross-dependencies:** each capability can expose a small set of clear entry points.
- **Clearer ownership:** a team owning a capability can work within a defined scope.
- **Supports evolution:** a capability can be extracted into a separate module or deployable when justified.

### 4.2. Naming in Business Terms

Prefer names that domain experts understand, such as `sales`, `inventory`, `pricing`, `fulfillment`, or `customercare`. Avoid framework- or implementation-tied names like `springservices`, `database`, or `restcontrollers` at the top business package level.

Names should be stable and express responsibility. If an `order` package contains payment processing, inventory, shipping, and customer support, that may signal the scope is too broad or the name fails to reflect real responsibilities.

## 5. Combining Bounded Contexts with Package Structure

Business capability is a useful axis for grouping functional areas, while bounded context is where a valid model and language are defined. When a capability has its own model, bounded contexts can serve as package or module boundaries.

For example, a retail system might have these bounded contexts:

- **Sales Context:** shopping cart, orders, order confirmation conditions, and sales policies.
- **Inventory Context:** stock quantities, stock reservation, stock release, and stock adjustments.
- **Payment Context:** transactions, payment recording, refunds, and reconciliation.
- **Fulfillment Context:** packing, shipping handover, and delivery tracking.
- **Customer Support Context:** support tickets, communications, and complaint handling.

In code, contexts can be organized into corresponding top-level packages. Each context keeps its own model and communicates through published contracts.

### 5.1. Do Not Share One Model Merely Because Names Match

For example, `Customer` can mean different things:

- Sales needs the buyer, billing address, and order history.
- Payment needs the payer, payment methods, and reconciliation details.
- Support needs the contact person, communication channels, and support ticket history.

Do not create a single `Customer` class in a `common` package and have every context depend on it if the models have different rules and lifecycles. Each context can have its own data types, or use a clearly defined shared reference identifier if that is genuinely a stable contract.

### 5.2. One Capability Can Include Multiple Contexts

A capability like enterprise customer management may encompass multiple models or contexts when rules and ownership differ. Conversely, one bounded context can support multiple related capabilities. Analyze language, responsibilities, and invariants before finalizing package structure.

## 6. Organizational Pattern Inside a Bounded Context

After defining top-level packages by context, the internals can be organized by responsibility layers. A common pattern separates domain, application, infrastructure, and interface into sub-packages.

```text
com.example.shop
├── sales
│   ├── domain
│   │   ├── model
│   │   ├── policy
│   │   ├── event
│   │   └── repository
│   ├── application
│   │   ├── command
│   │   ├── query
│   │   └── port
│   ├── infrastructure
│   │   ├── persistence
│   │   ├── messaging
│   │   └── external
│   └── presentation
│       └── rest
├── inventory
│   ├── domain
│   ├── application
│   ├── api
│   ├── infrastructure
│   └── presentation
└── payment
    ├── domain
    ├── application
    ├── infrastructure
    └── presentation
```

This is a reference layout, not a mandatory structure. Simple contexts can use fewer packages; large contexts can divide by internal use case or capability. What matters is keeping responsibilities and dependency directions clear.

### 6.1. Domain

The `domain` package contains the bounded context's business model and rules:

- Entities and Value Objects.
- Aggregates and invariants.
- Domain Services when behavior does not naturally belong to an entity/value object.
- Domain Events.
- Business policies or specifications.
- Repository interfaces if domain/application needs to abstract aggregate persistence.

Domain should not depend on web frameworks, ORMs, message brokers, or database details. It should express business logic in the context's language.

### 6.2. Application

The `application` package orchestrates use cases. It receives external requests, loads required models via ports, invokes domain behavior, persists results, and emits integration messages according to defined workflows.

Application services should not become the home for all business rules. If a condition or decision belongs to the domain model, place it in the domain model or appropriate policy. Application primarily coordinates sequencing and transaction boundaries.

### 6.3. Infrastructure

The `infrastructure` package implements technical details:

- Repository implementations using JPA, JDBC, or another storage technology.
- Adapters for message brokers and external systems.
- Client, serialization, and transaction configurations.
- Outbox, inbox, or technical integration mechanisms.

Infrastructure depends on abstractions defined by domain/application. Domain should not import infrastructure implementations in return.

### 6.4. Presentation or Inbound Adapters

The `presentation` package contains REST controllers, GraphQL resolvers, consumer endpoints, or other input interfaces. It converts requests into application commands/queries and translates results into appropriate responses.

Controllers should remain thin: validate input formats, verify access at the appropriate layer, call the use case, and map results. Do not place critical domain rules in controllers.

## 7. Java Example: Structuring by Context

Suppose a Java application implements a modular monolith for retail. The package structure might look like:

```text
src/main/java/com/acme/retail
├── sales
│   ├── domain
│   │   ├── order
│   │   │   ├── Order.java
│   │   │   ├── OrderLine.java
│   │   │   └── OrderId.java
│   │   ├── pricing
│   │   └── event
│   ├── application
│   │   ├── PlaceOrderUseCase.java
│   │   └── ConfirmOrderHandler.java
│   ├── infrastructure
│   │   └── persistence
│   └── presentation
│       └── OrderController.java
├── inventory
│   ├── domain
│   │   ├── stock
│   │   └── reservation
│   ├── application
│   ├── api
│   ├── infrastructure
│   └── presentation
└── payment
    ├── domain
    ├── application
    ├── infrastructure
    └── presentation
```

A use case in the Sales Context can depend on a port owned by Sales itself:

```java
package com.acme.retail.sales.application.port;

import com.acme.retail.sales.domain.order.OrderId;
import com.acme.retail.sales.domain.order.OrderLine;
import java.util.List;

public interface StockReservation {
    ReservationResult reserve(
            OrderId orderId,
            List<OrderLine> lines
    );
}
```

The port expresses Sales's need: it needs to request stock reservation. It does not need to know whether Inventory uses REST, messaging, or calls another Java module.

Inventory exposes a dedicated API containing only the Published Language and needed facade. For example, the `inventory.api` package may provide:

In Java, each `public` top-level type declared below is placed in its own correspondingly named file.

The examples use `record` and `Stream.toList()`, suitable for Java 16 and later. For older Java versions, regular immutable classes and corresponding collectors can be used.

```java
package com.acme.retail.inventory.api;

import java.util.List;

public interface InventoryApi {
    ReservationResponse reserve(ReservationRequest request);
}

public record ReservationRequest(
        String orderReference,
        String locationId,
        List<ReservationItem> items
) {}

public record ReservationItem(String sku, int quantity, String unit) {}

public record ReservationResponse(
        String reservationId,
        String status
) {}
```

On the Sales side, an adapter in `sales.infrastructure` implements the port needed by application and translates Sales types to Inventory's Published Language:

```java
package com.acme.retail.sales.infrastructure.inventory;

import com.acme.retail.inventory.api.InventoryApi;
import com.acme.retail.inventory.api.ReservationItem;
import com.acme.retail.inventory.api.ReservationRequest;
import com.acme.retail.sales.application.port.StockReservation;
import com.acme.retail.sales.application.port.ReservationResult;
import com.acme.retail.sales.domain.order.OrderId;
import com.acme.retail.sales.domain.order.OrderLine;
import java.util.List;

public final class InventoryStockReservationAdapter
        implements StockReservation {

    private final InventoryApi inventoryApi;

    public InventoryStockReservationAdapter(InventoryApi inventoryApi) {
        this.inventoryApi = inventoryApi;
    }

    @Override
    public ReservationResult reserve(OrderId orderId, List<OrderLine> lines) {
        var request = new ReservationRequest(
                orderId.value(),
                "default-location",
                lines.stream()
                        .map(line -> new ReservationItem(
                                line.sku().value(),
                                line.quantity().value(),
                                "piece"))
                        .toList());

        var response = inventoryApi.reserve(request);
        return ReservationResult.from(response.reservationId(), response.status());
    }
}
```

In the example, `InventoryApi` and the records belong to Inventory's Published Language; `StockReservation` and `ReservationResult` belong to Sales's needs; the adapter bridges the two models. Location and unit values in the example are illustrative; a real system must obtain them from appropriate business data. When running in the same process, the adapter can call Inventory's public facade. When split across processes, the `InventoryApi` implementation can use HTTP or a message broker without changing Sales's domain model.

Example of an application service in Sales depending on a Sales-owned port:

```java
package com.acme.retail.sales.application;

public final class PlaceOrderHandler {
    private final OrderRepository orders;
    private final StockReservation stockReservation;

    public PlaceOrderHandler(
            OrderRepository orders,
            StockReservation stockReservation
    ) {
        this.orders = orders;
        this.stockReservation = stockReservation;
    }

    public PlaceOrderResult handle(PlaceOrderCommand command) {
        // Create and validate the order using the Sales model.
        // Call the Sales port; the adapter converts to Inventory's API.
        // Save and return results per use-case rules.
        return PlaceOrderResult.accepted();
    }
}
```

The body is abbreviated to focus on package structure. In a real system, transactions, timeouts, uncertain results, idempotency, and compensating workflows must be handled according to business requirements.

## 8. Dependency Rules Between Packages

Organizing packages by context is meaningful only if boundaries are enforced in source code. If `sales` can import every internal class of `inventory`, the two packages remain tightly coupled even though they sit in different directories.

### 8.1. Fundamental Rules

- Domain depends only on necessary abstractions and domain types.
- Application orchestrates domain and depends on ports required by use cases.
- Infrastructure implements ports and depends on libraries or external systems.
- Presentation calls application and does not enforce business rules itself.
- Other contexts use only permitted public contracts.
- Never directly access internal repositories, entities, or data tables of another context.

Dependency direction inside a context can typically be illustrated as:

```mermaid
flowchart TD
    P[Presentation / Inbound Adapter] --> A[Application]
    I[Infrastructure Adapter] --> A
    A --> D[Domain Model]
    A --> PORT[Ports]
    I -. implements .-> PORT
```

Arrows represent source-code dependencies at a high level. Concrete layouts may vary, yet domain should not be forced to depend on frameworks or storage details.

### 8.2. Do Not Call Another Context's Repository

Example of what not to do:

```java
// Sales directly accesses Inventory's internal repository.
InventoryStockEntity stock = inventoryJpaRepository.findBySku(sku);
```

This couples Sales to Inventory's persistence model and storage implementation. If Inventory changes its schema or available-stock calculation, Sales may have to change as well.

Instead, Sales should call a use case or public contract like `InventoryGateway`, receive a semantically meaningful result, and translate it into its own model.

### 8.3. Avoid Circular Dependencies

If Sales imports Inventory while Inventory imports Sales, the two contexts are no longer independent. Review contract ownership and dependency direction. Ways to resolve this:

- Place the Published Language or integration contract in a package/API with a clear owner.
- Use a port defined by the caller and an adapter connecting to the provider.
- Use events to notify of changes when synchronous replies are not needed.
- Use an ACL when the two models differ substantially.

Do not create a giant `shared` package just to break circular dependencies. Only share types that are truly stable, have common meaning, and have clear governance rules.

## 9. Enforcing Boundaries in Java

Java provides several mechanisms to help control access, though package names alone do not create strict module boundaries.

### 9.1. Use Package-Private Intentionally

In Java, members without `public`, `protected`, or `private` have package-private access. Classes in the same package can access them, while classes in other packages cannot use them directly.

This helps keep implementations internal. For example, expose only necessary facades or interfaces as `public`; keep internal handlers, mappers, and helpers package-scoped when appropriate.

However, package-private alone does not protect an entire bounded context if sub-packages expose too many public classes or if contexts share an overly permissive parent package.

### 9.2. Use the Java Platform Module System When Appropriate

JPMS lets you define modules with `module-info.java` and export only the packages meant to be public. For example:

```java
module com.acme.retail.inventory {
    exports com.acme.retail.inventory.api;

    requires java.logging;
}
```

Internal Inventory packages that are not exported cannot be accessed by other modules under standard JPMS rules. JPMS strengthens compile-time boundaries, though frameworks, reflection, tests, and application packaging must be considered.

### 9.3. Use Build Modules for Stronger Isolation

A modular monolith can be divided into multiple Gradle/Maven modules in the same repository. Each module publishes an API and declares dependencies explicitly. This catches invalid dependencies earlier than package conventions alone.

There is no need to create a build module for every package. Promote a bounded context to a build module only when benefits in ownership, dependency control, builds, or reuse outweigh configuration and maintenance overhead.

## 10. Choosing an Appropriate Granularity

There is no single package tree right for every application. You can choose a simpler or more detailed structure depending on context size, number of use cases, business complexity, and how the team works.

### 10.1. Small Context

A context with few behaviors can use a compact structure:

```text
inventory
├── InventoryFacade.java
├── Stock.java
├── Reservation.java
├── InventoryRepository.java
└── JpaInventoryRepository.java
```

When responsibilities are still simple, creating many empty package layers can increase navigation without increasing clarity.

### 10.2. Medium Context

As more use cases and adapters appear, you can separate:

```text
inventory
├── api
├── domain
├── application
├── infrastructure
└── presentation
```

### 10.3. Large Context

A large context can split further by internal capability or use-case group, then place responsibility layers within each scope as needed:

```text
inventory
├── stock
│   ├── domain
│   ├── application
│   └── infrastructure
├── reservation
│   ├── domain
│   ├── application
│   └── infrastructure
├── replenishment
│   ├── domain
│   ├── application
│   └── infrastructure
└── api
```

Only split further when parts have sufficiently distinct goals, rules, lifecycles, or rates of change. If every sub-package still needs to access everything in the others, further decomposition may only deepen the directory tree.

## 11. Capability-Based and Layer-Based Packaging Can Be Combined

You do not have to choose strictly one over the other. A common approach is **packaging by capability/context at the top level**, then **packaging by layer or adapter inside**.

For example:

```text
com.acme.retail
├── sales                 # Capability / Bounded Context
│   ├── domain            # Domain layer
│   ├── application       # Use case orchestration
│   ├── infrastructure    # Persistence and outbound adapters
│   └── presentation      # Inbound adapters
├── inventory             # Capability / Bounded Context
│   ├── domain
│   ├── application
│   ├── infrastructure
│   └── presentation
└── payment               # Capability / Bounded Context
    ├── domain
    ├── application
    ├── infrastructure
    └── presentation
```

This structure keeps classes related to a business area close together while still showing dependency direction inside each context. It also makes moving a context to a separate build module or deployable easier when needed without having to extract code out of shared technical packages.

## 12. Naming and Managing `shared`, `common`, and `kernel` Packages

Shared packages often start small yet easily become catch-alls for anything without a clear home. Set clear criteria before putting a type there.

### 12.1. When Is Sharing Appropriate?

A type may be suitable for sharing when:

- It truly has the same meaning across consuming contexts.
- It is stable and changes follow a clear coordination process.
- It does not pull in business rules specific to one context.
- It has a defined owner and usage purpose.
- The cost of sharing is lower than the cost of translation or maintaining duplicates.

For example, a purely technical `CorrelationId` type can be shared. However, `Money`, `Customer`, `Product`, or `Address` are not automatically shared concepts; each context may require different rules, units, or lifecycles.

### 12.2. Shared Kernel in DDD

A Shared Kernel is a part of a model agreed upon and shared by two or more contexts/teams. It differs from an arbitrary `common` package. The shared portion must have a small scope, shared ownership, a change process, and compatibility tests.

If two teams cannot coordinate changes, a Shared Kernel can create more coupling than benefit. In that case, two separate models with adapters or mappings may be safer.

### 12.3. Avoid Unbounded Utility Packages

A `util` or `common` package should not contain business logic merely because multiple places call it. Place rules in the context that owns them. If a function looks shared yet has different meanings, keep separate implementations and name them after the business domain.

## 13. Organizing Tests by Bounded Context

Test structure should make it quick to identify the scope of behavior under test. It can mirror the main package structure:

```text
src/test/java/com/acme/retail
├── sales
│   ├── domain
│   ├── application
│   └── architecture
├── inventory
│   ├── domain
│   ├── application
│   └── architecture
└── integration
    ├── sales_inventory
    └── payment_sales
```

Test groups can include:

- **Domain unit tests:** verify invariants, entity behavior, value objects, and policies.
- **Application tests:** verify use-case orchestration and ports.
- **Adapter tests:** verify repositories, API clients, and message publishers/consumers.
- **Contract tests:** verify Published Language and contracts between contexts.
- **Architecture tests:** verify dependency rules, package access, and disallow cross-dependencies.
- **End-to-end tests:** verify selected critical business flows across multiple contexts.

Do not rely solely on end-to-end tests to verify every rule. Domain tests are usually fast and pinpoint where behavior fails; contract tests catch contract drift between contexts.

## 14. Enforcing Dependencies with Architecture Tests

Package rules should be verified automatically once a system grows large enough. Tools like ArchUnit can express dependency rules in Java tests.

Conceptual example: domain must not depend on presentation or infrastructure:

```java
@AnalyzeClasses(packages = "com.acme.retail")
class DomainDependencyTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnAdapters =
        noClasses()
            .that().resideInAnyPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..presentation..", "..infrastructure..");
}
```

Rules for contexts can be added:

```java
@ArchTest
static final ArchRule salesMustNotUseInventoryInternals =
    noClasses()
        .that().resideInAnyPackage("..sales..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..inventory.domain..", "..inventory.infrastructure..");
```

This example illustrates the idea; adjust package patterns to match the actual structure. If Sales is allowed to use `inventory.api`, forbid only internal packages and permit the public API. Architecture tests should reflect real contracts rather than blocking every dependency mechanically.

## 15. Roadmap for Refactoring from Layer Packages to Context Packages

You do not have to rewrite the entire application. You can migrate incrementally starting with a business capability that has a clear boundary.

### Step 1: Audit Current Dependencies

List key use cases, classes, repositories, entities, controllers, and dependencies among them. Identify which classes belong to which capabilities and where unrelated business areas are mixed together.

### Step 2: Pick a Capability to Pilot

Choose an area with a relatively clear boundary, few external dependencies, or active need for change. It does not have to be the largest module. A small pilot lets the team validate package conventions before scaling out.

### Step 3: Define the Bounded Context and Model

Clarify terminology, rules, data, and ownership. Do not simply move files by table name or controller. Each class should be placed according to business responsibility and the model it serves.

### Step 4: Create the Context-Level Package

Move the capability's components into the new package. Early on, old adapters or compatibility facades can be kept to avoid changing external behavior.

### Step 5: Move Rules Back to the Right Domain Model

Extract rules from controllers or technical services when they truly belong to the business. Ensure domain does not depend on frameworks or persistence.

### Step 6: Establish APIs and Dependency Rules

Expose only necessary types and use cases. Convert direct calls across packages into appropriate contracts, ports, or events. Add architecture tests to prevent unwanted dependencies from creeping back.

### Step 7: Update Tests and Documentation

Move or add context-scoped tests, and update package diagrams, guidelines, and ownership. Verify cross-context flows after each wave of changes.

### Step 8: Iterate and Remove Legacy Paths

Once the first capability stabilizes, apply conventions to the next area. Remove legacy facades or packages once no consumers remain. Do not maintain two structures in parallel indefinitely.

## 16. Before-and-After Comparison Example

Suppose an application initially has:

```text
com.acme.retail
├── controller
│   ├── OrderController.java
│   ├── StockController.java
│   └── PaymentController.java
├── service
│   ├── OrderService.java
│   ├── StockService.java
│   └── PaymentService.java
├── repository
│   ├── OrderRepository.java
│   ├── StockRepository.java
│   └── PaymentRepository.java
└── entity
    ├── OrderEntity.java
    ├── StockEntity.java
    └── PaymentEntity.java
```

After bounded context analysis, it can be organized as:

```text
com.acme.retail
├── sales
│   ├── api
│   ├── domain
│   ├── application
│   ├── infrastructure
│   └── presentation
├── inventory
│   ├── api
│   ├── domain
│   ├── application
│   ├── infrastructure
│   └── presentation
└── payment
    ├── api
    ├── domain
    ├── application
    ├── infrastructure
    └── presentation
```

The key difference is that readers can identify responsibilities by business area and inspect each context's public API. However, renaming folders alone is not enough. Model ownership must be transferred, cross-access reduced, and dependency rules enforced for boundaries to take effect.

## 17. Package Structure Evaluation Checklist

Before considering a package structure well-suited to DDD, verify:

- [ ] Top-level packages represent business capabilities or bounded contexts with clear business meaning.
- [ ] Package names use terminology domain experts can recognize.
- [ ] Each context owns its own model and rules.
- [ ] Classes serving the same use case are grouped close together.
- [ ] Domain does not depend on frameworks, databases, or UIs.
- [ ] Application orchestrates use cases rather than becoming a container for all rules.
- [ ] Infrastructure implements adapters and ports at the proper boundaries.
- [ ] Other contexts access only public contracts.
- [ ] No direct access to internal repositories or entities of other contexts exists.
- [ ] No circular dependencies exist between contexts.
- [ ] Any `common` or `shared` package has a clear scope and owner.
- [ ] Tests and architecture rules protect critical dependencies.
- [ ] Granularity does not create excessive empty packages or unnecessary abstractions.
- [ ] The structure supports how development teams own and evolve the business.

## 18. Connecting with Other Parts of DDD

Organizing packages by bounded context is how the outcomes of **Strategic Design** are reflected in source-code structure. Domains, subdomains, and business capabilities help understand business areas; bounded contexts define where a model and language apply; a Context Map describes relationships between contexts. From there, packages and modules can be designed to reflect ownership and integration contracts.

Inside each context, **Tactical Design** provides concepts like entities, value objects, aggregates, repositories, and domain events to express rules. Package structure should keep these concepts within the right scope while keeping infrastructure details outside the domain model.

A good package structure is not judged by the number of layers or directories. It has value when developers can find the right business area, understand ownership, modify a model with a predictable blast radius, and keep bounded contexts communicating through clear contracts.
