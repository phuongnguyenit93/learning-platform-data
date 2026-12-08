# Organizing Java Packages by Bounded Context and Preventing Unintended Cross-Dependencies

In a DDD application, how Java packages are organized directly affects the visibility of boundaries between business areas. If all entities live in one package, all services in another package, and every repository is grouped in one place, the source code structure can cause bounded contexts to depend on each other even when the domain model distinguishes them. A change in Sales can break Inventory; a controller can call a Billing repository directly; or one context can import an internal entity of another context.

DDD requires each bounded context to have its own model, language, and responsibilities. Java packages, visibility, modules, and architecture testing tools help realize those boundaries at the source-code level. However, packages do not create a bounded context on their own. A bounded context is a domain model boundary; a package is one of the mechanisms for organizing code and controlling dependencies.

This lesson presents how to organize a modular monolith by bounded context, divide layers inside each context, define public APIs and internal implementations, direct dependencies, use Java visibility and JPMS, and apply ArchUnit or Spring Modulith to detect unintended cross-dependencies. The goal is to make the code structure support domain boundaries and help detect violations early.

## 1. Bounded Context and Java Package Are Not the Same Concept

A **Bounded Context** is the boundary within which a domain model and Ubiquitous Language have a consistent meaning. The same word can carry different meanings in different contexts. For example, Sales views an Order as a purchase commitment; Shipping views a Shipment as a delivery unit; Billing views an Invoice as an accounts-receivable document. These models are related, but they should not be merged into a single shared model.

A **Java package** is a mechanism for grouping types and names within a namespace. Packages help organize code, limit naming conflicts, and support package-level access control. A package does not know domain concepts, does not guarantee that a group of classes belongs to the same bounded context, and does not prevent all dependencies between packages.

| Concept | Question It Answers | Example |
| --- | --- | --- |
| Bounded Context | Which domain model and business language has its own boundary? | Sales, Inventory, Billing |
| Java package | How are Java types grouped and named? | com.acme.shop.sales |
| Maven/Gradle module | Which part of the source code is built and depended on as a unit? | sales-module, inventory-module |
| JPMS module | Which Java module reads or exports which packages? | module com.acme.shop.sales |
| Spring Modulith module | Which Spring application package/module has a defined API and dependencies? | sales application module |

A bounded context can be implemented using one or more Java packages, Maven modules, or services. Conversely, a package does not automatically correspond to a bounded context just because its package name matches a business name.

### 1.1. Domain Boundaries Must Be Defined First

Before creating folders, the team needs to determine:

- Which context owns the data and rules for a concept?
- Which behaviors belong to that context?
- What information do other contexts need to know?
- What data is published via APIs or events?
- Which models are only internal representations?
- Are there any terms that share the same name but have different meanings across contexts?

Only after understanding the boundaries should packages and modules be chosen to reflect them. If you start with a technical-layer structure and try to group business areas later, cross-dependencies have usually already formed before the boundaries are clarified.

## 2. Signs That Package Structure Is Blurring Bounded Contexts

Several common structures cause models to become tightly coupled:

~~~text
com.acme.shop
  controller
  service
  repository
  entity
  dto
  util
~~~

As the project grows, the `entity` package can contain Customer, Order, Product, Invoice, Payment, and Shipment. The `service` package contains logic for all concepts. From a package perspective, every business area sits right next to every other and can easily import across boundaries.

Other signs include:

- Sales directly imports JPA entities or repositories belonging to Billing.
- Inventory calls an internal Sales service to change order status.
- A `common` package holds entities, enums, and services shared across multiple contexts despite differing semantics.
- A controller accesses repositories of another context to assemble a response.
- A small change forces modifications across multiple modules because internal classes have become public dependencies.
- It is impossible to tell which package is responsible for a business rule.
- Unit tests for one context require bootstrapping multiple unrelated contexts.

A good package structure should make domain boundaries immediately recognizable when opening the directory tree and make invalid dependencies difficult to introduce.

## 3. Organizing Packages by Bounded Context

For a modular monolith, an easy-to-understand starting point is placing top-level packages by bounded context:

~~~text
com.acme.shop
  sales
  inventory
  billing
  shipping
  identity
~~~

Each context owns its model and implementation components. Inside a context, code can be further divided by layer or by feature depending on scale.

Example:

~~~text
com.acme.shop
  sales
    api
    application
    domain
    infrastructure
  inventory
    api
    application
    domain
    infrastructure
  billing
    api
    application
    domain
    infrastructure
  shipping
    api
    application
    domain
    infrastructure
~~~

Looking at the structure, a reader sees that Sales, Inventory, Billing, and Shipping are distinct business areas. Subpackages represent responsibilities inside each context.

### 3.1. Benefits of Package-by-Context

- Concepts sharing the same business language stay close together.
- The owner of a rule can be found more quickly.
- Cross-imports between models are reduced.
- Dedicated dependency rules can be set per context.
- It is easier to extract a context into a separate build module or service if justified.
- Code reviews are supported along domain boundaries.

### 3.2. Do Not Split Contexts Solely by Database Tables

Two tables with a foreign key relationship do not necessarily belong to the same bounded context. An Order may reference a Customer, yet Sales and Identity/Customer Management may own different models. Conversely, one bounded context may use multiple tables to store a single concept.

Packages should reflect ownership and business language, not copy the schema structure verbatim.

## 4. Dividing Layers Inside Each Context

Within each bounded context, responsibilities can be divided as follows:

| Package | Responsibility | Example |
| --- | --- | --- |
| api | Inbound adapters and published contracts | REST controller, request/response DTO |
| application | Use case orchestration | command/query handler, application service |
| domain | Business rules and domain model | aggregate, entity, value object, policy |
| infrastructure | Technical details and outbound adapters | JPA repository adapter, message publisher, HTTP client |

Detailed example:

~~~text
com.acme.shop.sales
  api
    OrderController.java
    CreateOrderRequest.java
    OrderResponse.java
  application
    PlaceOrderHandler.java
    ConfirmOrderHandler.java
    GetOrderDetailsHandler.java
    port
      CustomerInformation.java
      OrderRepository.java
  domain
    Order.java
    OrderId.java
    OrderLine.java
    Money.java
    OrderPricingPolicy.java
    OrderDomainService.java
  infrastructure
    persistence
      JpaOrderRepository.java
      OrderJpaEntity.java
    customer
      CustomerInformationAdapter.java
    messaging
      OrderEventPublisher.java
~~~

This is an illustrative structure. Small projects may not need deep package nesting yet; large projects may divide `domain` by subdomain or aggregate. What matters is not letting technical layers become a container for the logic of multiple bounded contexts.

### 4.1. Domain Does Not Depend on Adapters

The domain model should be independent of REST, JPA, message brokers, and frameworks. If the domain needs an external capability, it can define a port/interface in the required language and let infrastructure implement it.

For example, Sales may need customer information to determine pricing conditions. Domain/application can use an abstraction such as `CustomerPricingInformation`; an adapter calls an API or reads a published contract from the context that owns that information.

The domain should not import `CustomerJpaEntity` or call `RestTemplate`/`WebClient` directly to fetch data.

### 4.2. Application Orchestrates, Domain Decides

An application handler loads aggregates, invokes behavior, and saves results. It can coordinate transactions, authorization, and messaging. Invariants still belong to aggregates or domain services.

If a Sales application service calls an Inventory repository to modify stock levels, the context boundary has been crossed. Instead, Sales sends a command or request through a contract published by Inventory.

## 5. Package-by-Layer and Package-by-Feature

Two common organization approaches:

**Package-by-layer** groups classes by technical role, such as controller, service, repository, and entity.

**Package-by-feature/context** groups classes by capability or business area, such as sales, inventory, and billing.

| Criterion | Package-by-layer | Package-by-feature/context |
| --- | --- | --- |
| Finding classes by technical kind | Easy | May require opening feature packages |
| Seeing domain boundaries | Hard when multiple contexts exist | Clearer |
| Changing a feature | May touch many global packages | Usually localized to one area |
| Controlling dependencies between contexts | Harder when all classes share the same layer | Easy to set rules per context |
| Best suited for | Small applications, few business areas | Applications with multiple capabilities/contexts |

In DDD, top-level packages by bounded context are usually an appropriate starting point. Inside each context, the team can use layers or features depending on complexity.

### 5.1. You Do Not Need One Approach for Every Package

Top-level packages can be organized by context, features can be used inside a context, and each feature can contain a few layers. For example:

~~~text
sales
  order
    api
    application
    domain
    infrastructure
  pricing
    application
    domain
  customer-view
    application
    infrastructure
~~~

This structure fits when Sales has multiple internal capabilities. However, avoid splitting too early when it forces a simple use case to pass through too many packages.

## 6. Dependency Rules Between Layers

A package structure is useful when paired with clear dependency rules. A commonly used direction:

~~~mermaid
flowchart TD
    API[API adapters] --> APP[Application]
    INFRA[Infrastructure adapters] --> APP
    APP --> DOMAIN[Domain model]
    APP --> PORTS[Ports / contracts]
    INFRA --> PORTS
    DOMAIN -->|Does not depend on| INFRA
    DOMAIN -->|Does not depend on| API
~~~

Explanation:

- API adapters call application use cases.
- Application depends on the domain model and required ports.
- Infrastructure implements ports and connects to external technologies.
- Domain does not depend on controllers, JPA repository implementations, message brokers, or frameworks.
- Infrastructure may depend on domain types if needed for conversion or persistence, but domain does not call back into infrastructure.

### 6.1. Dependency Inversion

If application needs to save an Order, it can depend on an `OrderRepository` interface defined at the application/domain boundary. A JPA adapter implements that interface. In doing so, application does not need to know about Hibernate or a specific database.

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository repository;
    private final OrderMapper mapper;

    @Override
    public Optional<Order> findById(OrderId id) {
        return repository.findById(id.value())
                .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }
}
~~~

This is a general example. If a domain aggregate is managed directly by JPA, the implementation can be simpler. Whichever approach is chosen, the interface and implementation need a clear owner, and the domain must not depend on adapter classes.

### 6.2. Do Not Let Package Names Mislead Dependency Direction

Naming a package `domain` does not automatically make it independent. If a class in `domain` imports Spring, JPA, or an HTTP client, the dependency still exists. You must inspect imports and the build graph, not rely solely on folder names.

## 7. Distinguishing a Context's Public API from Internal Implementation

A bounded context should expose a communication surface small enough for other contexts to use. Everything else should be treated as internal.

For example, Sales might publish:

- Commands/APIs to request placing or confirming an order if other contexts genuinely need them.
- Query contracts to retrieve permitted shared order information.
- Integration events such as `OrderPlaced` or `OrderConfirmed`.
- DTOs or schemas with stable semantics.

Sales should not publish:

- JPA entities and repository implementations.
- Internal collections of an aggregate.
- Internal policies that have no meaning outside the context.
- Helper classes serving only implementation details.
- Database tables or package structures as integration contracts.

### 7.1. A Public API Does Not Have to Be a REST API

In a modular monolith, one context can publish a Java interface or internal application contract for another context. When asynchronous communication is needed, it can publish integration events. A REST endpoint is just one kind of adapter.

What matters is that the contract has clear meaning, ownership, and versioning; not the specific transport protocol.

### 7.2. Public DTOs Are Not Domain Entities

A `SalesOrderSummary` can contain an order ID, public status, and required total amount. Other contexts do not need to import the Sales `Order` aggregate or access `OrderRepository`. Public DTOs help the producer retain the right to change its internal model.

## 8. How Java Access Modifiers Help Protect Boundaries

Java provides four common access levels:

| Modifier | Access Scope |
| --- | --- |
| private | Inside the declaring class |
| package-private (no modifier) | Classes in the same package |
| protected | Same package and subclasses according to Java rules |
| public | Anywhere the type/member is accessible per module/classpath visibility |

Package-private is a useful tool for keeping implementation internal. For example, child entities and helpers do not need to be `public` if they are only used by the aggregate root in the same package.

~~~java
package com.acme.shop.sales.domain;

public final class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    public void addLine(ProductId productId, Quantity quantity) {
        lines.add(new OrderLine(productId, quantity));
    }
}

final class OrderLine {
    private final ProductId productId;
    private final Quantity quantity;

    OrderLine(ProductId productId, Quantity quantity) {
        this.productId = productId;
        this.quantity = quantity;
    }
}
~~~

`OrderLine` has no modifier, so only classes in the same package can access it. This helps restrict code outside the package from manipulating child entities directly.

### 8.1. A Subpackage Is Not a Child Package for Access Control

A very common misconception: `com.acme.shop.sales.domain` and `com.acme.shop.sales.domain.order` are two separate packages in Java. Package-private members of the first package are not automatically accessible from the second package.

Dot-separated package names form a hierarchy only as a namespace; they do not create a parent-child visibility relationship. If package-private access is needed, classes must reside in the exact same package.

### 8.2. Public Does Not Mean a Public API Between Bounded Contexts

A `public` class can be accessed by any code in the same module/classpath if it knows the name. Java packages do not prevent another context from importing that class. Therefore, restricting a public API requires module boundaries or architecture testing tools.

### 8.3. Do Not Overuse protected

`protected` is often useful for inheritance, but using it to "open up" domain entities to other packages can increase coupling. Prefer clear public behavior on the aggregate root and keep unnecessary implementation details `package-private` or `private`.

## 9. Using JPMS to Define Modules and Exports

The Java Platform Module System (JPMS, since Java 9) lets you declare modules, dependencies, and exported packages. It adds a module-level layer of control alongside access modifiers.

For example, the Sales module can declare:

~~~java
module com.acme.shop.sales {
    requires com.acme.shop.sharedkernel;

    exports com.acme.shop.sales.api;
    exports com.acme.shop.sales.contract;
}
~~~

The `domain`, `application`, and `infrastructure` packages are not exported to other modules. Code inside the Sales module can still use those packages according to normal Java visibility, but other modules cannot access public types in unexported packages under standard JPMS rules.

### 9.1. requires and exports

- `requires` declares a module that must be read.
- `exports` exposes a package to other modules.
- `exports ... to` restricts an exported package to specific modules.
- `opens` allows reflection access to a package as needed, typically for serialization or persistence frameworks.

~~~java
module com.acme.shop.sales {
    requires com.acme.shop.sharedkernel;

    exports com.acme.shop.sales.contract
        to com.acme.shop.shipping;
}
~~~

This example allows only the Shipping module to read the `contract` package of Sales. Module syntax and configuration should match the Java version and frameworks in use.

### 9.2. JPMS Does Not Replace Bounded Context Design

JPMS controls module dependencies and package visibility. It does not define domain terminology, ownership, or business invariants. One Java module can hold multiple bounded contexts if poorly designed; one bounded context can also be implemented across multiple modules.

### 9.3. Framework Reflection Must Be Considered

Spring, JPA providers, and serialization libraries may require reflection access to constructors, fields, or packages. When using JPMS, the team may need targeted `opens` directives. Do not open an entire domain package to every module if only one framework needs access to certain types.

## 10. Organizing a Modular Monolith by Bounded Context

A modular monolith runs multiple bounded contexts in a single process and typically uses one deployment pipeline, while keeping module boundaries clear.

You can organize a Maven multi-module build:

~~~text
shop
  pom.xml
  shared-kernel
  sales
  inventory
  billing
  shipping
  application-bootstrap
~~~

Or use a Gradle multi-project build with corresponding subprojects. Each module owns its own packages and API. The bootstrap module wires the modules together and configures the runtime.

### 10.1. When Is a Single Build Module Enough?

A single Java project with package-by-context can suffice when:

- The team is small and the codebase is still moderate in size.
- Independent build boundaries are not needed yet.
- Package rules and architecture tests are strictly enforced.
- Splitting build modules would add more configuration overhead than value.

### 10.2. When to Split Maven/Gradle Modules?

Splitting build modules is helpful when:

- Contexts have clear public APIs and large internal implementations.
- You want the compiler/build tool to enforce dependencies.
- Modules need to be built/tested independently.
- Multiple development teams own different contexts.
- You need to prepare for future deployment extraction.

Do not create a separate module for every small aggregate if the modules still have cyclic dependencies and lack clear APIs. Doing so only complicates the build.

### 10.3. You Do Not Need Microservices to Have Bounded Contexts

A Bounded Context is a model boundary; it is not synonymous with a microservice. A modular monolith can keep multiple contexts in one deployment and communicate via internal interfaces/events. Splitting into separate services is a deployment decision based on ownership, scale, team autonomy, availability, and operational cost.

## 11. Preventing Direct Dependencies Between Bounded Contexts

An important principle: other contexts should depend only on published contracts, not internal implementations.

Bad example:

~~~java
package com.acme.shop.shipping.application;

import com.acme.shop.sales.domain.Order;
import com.acme.shop.sales.infrastructure.persistence.JpaOrderRepository;

public class CreateShipmentHandler {
    private final JpaOrderRepository orders;
}
~~~

Shipping knows the domain entity and persistence implementation of Sales. When Sales changes its aggregate or ORM mapping, Shipping is affected.

A better direction:

~~~java
package com.acme.shop.shipping.application;

public record ShipmentOrderData(
        String orderReference,
        List<ShipmentLineData> lines,
        DeliveryAddressData destination
) {}

public interface SalesOrderInformation {
    Optional<ShipmentOrderData> findForShipment(String orderReference);
}
~~~

Shipping's adapter calls the contract published by Sales or consumes the corresponding integration events. In a modular monolith, the implementation can be wired via dependency injection without forcing Shipping to import Sales's internal repository.

### 11.1. Use IDs Instead of Sharing Entities

When two contexts relate to the same real-world subject, it is usually better to exchange reference IDs or an appropriate contract snapshot. There is no need to share the same `Customer` entity across Sales, Billing, and Identity.

For example:

- Sales uses `Buyer` in the language of selling.
- Billing uses `AccountDebtor` or `Payer` in the language of payments.
- Identity uses `UserAccount` for authentication.

Contexts can store external references or mappings between IDs. They do not need to share a single `Customer` class carrying fields from every context.

### 11.2. Anti-Corruption Layer

If one context must consume a contract or model from another context, an Anti-Corruption Layer (ACL) translates external data and semantics into the internal model. An ACL prevents the consumer's model from being dominated by the producer's naming and structure.

An ACL may include adapters, mappers, translators, and required ports. It should not become an empty pass-through layer; its primary responsibility is protecting the consuming context's language and model.

## 12. Shared Kernel and the `common` Package

A Shared Kernel is a part of the model that two or more bounded contexts agree to share and jointly take responsibility for changing. It has a small scope, clear governance, and coordination between teams.

Do not turn `shared-kernel` or `common` into a dumping ground for every class used in multiple places. Classes such as `Customer`, `OrderStatus`, `PaymentEntity`, or a business utility service are not automatically suitable for sharing.

### 12.1. What Might Be Suitable to Share

- ID types or primitive wrappers that truly have shared semantics.
- A few agreed-upon technical or domain-neutral value objects.
- Currency/unit types if they share the exact same definition and rules.
- Co-owned contracts or event schemas.

Even for these types, check whether they genuinely mean the same thing across contexts or merely share structural coincidence.

### 12.2. When Should You Not Share?

If Sales and Billing use the word "Customer" with different rules and data, do not create a shared `Customer` class just to save a few lines of mapping. Mapping between two models can be a necessary cost to preserve boundaries.

A growing Shared Kernel typically creates coupling: changing one field forces multiple contexts to upgrade together. Keep it small with a clear owner and decision process.

## 13. Enforcing Dependencies with ArchUnit

Package conventions only work if they are verified. ArchUnit lets you write architecture tests based on packages, classes, and bytecode dependencies.

For example, forbid Sales from directly depending on Billing's internal packages:

~~~java
@AnalyzeClasses(packages = "com.acme.shop")
class BoundedContextDependencyTest {

    @ArchTest
    static final ArchRule salesMustNotDependOnBillingInternals =
            noClasses()
                    .that().resideInAPackage("..sales..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage(
                            "..billing.domain..",
                            "..billing.application..",
                            "..billing.infrastructure.."
                    );
}
~~~

This illustrative rule uses package patterns; adjust it to match your real structure. If Billing publishes contracts in `billing.api` or `billing.contract`, Sales may be allowed to depend on that specific package.

### 13.1. Defining Dependency Direction Inside a Context

You can write rules forbidding `domain` from depending on `infrastructure` or `api`:

~~~java
@ArchTest
static final ArchRule salesDomainMustNotDependOnAdapters =
        noClasses()
                .that().resideInAPackage("..sales.domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "..sales.api..",
                        "..sales.infrastructure.."
                );
~~~

If the `domain` package has subpackages, the pattern must cover the right scope. Also remember that dependencies can arise through annotations, generic types, method signatures, or fields—not only visible `import` statements in a file.

### 13.2. Checking for Dependency Cycles

Dependency cycles between packages make changes hard to control. ArchUnit can check:

~~~java
@ArchTest
static final ArchRule boundedContextPackagesShouldBeFreeOfCycles =
        slices()
                .matching("com.acme.shop.(*)..")
                .should().beFreeOfCycles();
~~~

This rule needs to be tuned so that slices match actual context packages rather than accidentally grouping `bootstrap` or `sharedkernel` into the same pattern.

### 13.3. Including Architecture Tests in CI

Architecture tests should run alongside unit tests in the build pipeline. When a developer adds a disallowed cross-dependency, the build fails early and pinpoints the violated rule. Rules should have descriptive names and clear failure messages so they do not become a wall of hard-to-diagnose errors.

## 14. Spring Modulith Support for Application Module Boundaries

Spring Modulith is a project in the Spring ecosystem that helps model and verify application modules based on package structure. It can help detect dependencies between modules, expose interfaces, and test modules within a Spring application.

For example, top-level packages such as `sales`, `inventory`, and `billing` can be treated as application modules. The team can declare module metadata and verify dependencies according to the conventions of the Spring Modulith version in use.

~~~java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.sales;
~~~

A module can expose APIs or events permitted for use by other modules; internal packages should remain hidden through Spring Modulith's module mechanism.

### 14.1. Verifying Module Structure

In tests, `ApplicationModules` can be used to verify the structure:

~~~java
class ApplicationModuleStructureTest {
    @Test
    void modulesShouldRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Syntax and APIs may vary by Spring Modulith version. Check your project's dependencies and documentation for the exact version in use before applying directly.

### 14.2. Spring Modulith Does Not Replace Domain Analysis

The tool verifies package dependencies, module exposure, and certain application rules. It cannot decide whether Sales and Billing are truly two bounded contexts or whether a term has been understood properly. Those decisions still require knowledge crunching and collaboration with domain experts.

### 14.3. ArchUnit and Spring Modulith Can Complement Each Other

ArchUnit is flexible for package/class-level dependency rules. Spring Modulith provides a way to model application modules within the Spring ecosystem. You can use one or both depending on requirements; avoid duplicating the same rules across multiple tools without reason.

## 15. Spring Component Scanning and Dependency Injection

Spring wires components via dependency injection, but DI does not automatically protect bounded contexts. If every package is scanned and every bean can inject any other bean, one context can accidentally call an internal service of another context.

The team should:

- Define clear package and module boundaries before configuring component scanning.
- Use constructor injection so dependencies are explicit in the class.
- Inject only published contracts, never internal repository implementations of another context.
- Restrict configuration and bean exposure per module when needed.
- Avoid a service locator or application context lookup that allows arbitrary bean access.
- Use architecture tests to check the dependency graph rather than relying solely on conventions in code reviews.

### 15.1. DI Does Not Eliminate Dependencies

A class whose constructor accepts `BillingInternalService` still depends on `BillingInternalService` even though Spring instantiates that object. Dependency injection changes how objects are constructed, not the direction of dependency.

### 15.2. Avoiding Circular Dependencies

If a Sales service needs a Billing service and the Billing service also needs the Sales service, the two contexts may have unclear shared responsibilities. Identify appropriate events, contracts, or an orchestrating process. Using lazy injection or runtime configuration to break the cycle can hide a design problem instead of solving it.

## 16. Naming Packages and Classes Using the Domain Language

Context-level packages should use short, stable, recognizable names. In Java, package names are usually lowercase and follow reverse domain name format.

Example:

~~~text
com.acme.shop.sales
com.acme.shop.inventory
com.acme.shop.billing
~~~

Inside a context, class names should follow the Ubiquitous Language:

- Sales has `Order`, `Buyer`, `OrderPricingPolicy`.
- Inventory has `StockItem`, `Reservation`, `AvailableQuantity`.
- Billing has `Invoice`, `PaymentAuthorization`, `Refund`.
- Shipping has `Shipment`, `DeliveryRoute`, `DeliveryWindow`.

Do not force every context to share a single class just because the real-world name is the same. If two concepts have different meanings, name them according to their context so readers can tell them apart.

### 16.1. Avoid Overly Technical Top-Level Package Names

Root packages like `entity`, `manager`, `common`, `service`, or `util` do not communicate business areas. They may exist inside a context, but they should not replace bounded context names.

### 16.2. Do Not Name Packages After Teams If Teams Are Not Model Boundaries

Team-named packages can change when organizational staffing changes. A Bounded Context reflects business and model boundaries, which are usually more stable than org charts. A team may own one or more contexts, but packages should reflect the domain.

## 17. End-to-End Example: E-Commerce Modular Monolith

Suppose an e-commerce application has four bounded contexts: Sales, Inventory, Billing, and Shipping. The package structure could look like this:

~~~text
com.acme.shop
  sales
    api
    contract
    application
    domain
    infrastructure
  inventory
    api
    contract
    application
    domain
    infrastructure
  billing
    api
    contract
    application
    domain
    infrastructure
  shipping
    api
    contract
    application
    domain
    infrastructure
  bootstrap
  sharedkernel
~~~

Some dependency rules:

| Source | Allowed to Depend On | Not Allowed to Depend On |
| --- | --- | --- |
| sales.api | sales.application, sales.contract | billing.infrastructure, inventory.domain |
| sales.application | sales.domain, required ports/contracts | inventory.repository implementation |
| sales.domain | Internal domain types and pure abstractions | Spring, JPA, REST clients, packages of other contexts |
| sales.infrastructure | sales.domain/application ports, technical libraries | Billing's internal rules |
| shipping.application | shipping.domain, published Sales contracts | sales.domain.Order, sales.infrastructure.JpaOrderRepository |
| bootstrap | Public modules for wiring | Deep internal implementations unless necessary |

### 17.1. Communication Flow Between Sales and Inventory

When Sales places an order, it does not call `InventoryRepository` to adjust quantities. One of these approaches can be used:

- Sales sends a `ReserveStock` command to Inventory's contract.
- Sales emits an `OrderPlaced` event and Inventory reacts via choreography.
- A Process Manager coordinates the stock reservation step and subsequent steps.

Inventory receives the request, checks stock itself, and creates a reservation according to its own invariants. Sales receives the result via event or contract and updates the order status accordingly.

### 17.2. Bootstrap Is the Composition Root

The `bootstrap` package wires modules together and configures beans, transaction managers, brokers, and runtime settings. It may know about multiple modules for wiring, but it should not become a place for business rules. If `bootstrap` imports deeply internal classes, revisit module APIs and configuration mechanisms.

## 18. When Should You Extract a Build Module or Microservice?

Package-by-context is the first step. When a context needs more independent building, testing, releasing, or scaling, consider a separate build module. When independent deployment and network communication are needed, consider a microservice.

| Option | When Appropriate | Costs to Consider |
| --- | --- | --- |
| Packages in one project | Small codebase, boundaries verified by tests | Compiler does not prevent all cross-dependencies |
| Maven/Gradle module | Clear dependency/build boundaries needed | Build configuration and internal versioning |
| JPMS module | Module readability and package exports needed at runtime/compile time | Framework integration and reflection require configuration |
| Spring Modulith | Spring app needing application module boundaries | Adds conventions and verification tooling |
| Microservice | Genuine need for deployment autonomy, scaling, or isolation | Networking, observability, distributed consistency, operations |

Do not split into microservices just to fix an overgrown package. First clarify ownership, contracts, dependencies, and communication workflows. A modular monolith with clean boundaries is usually the right foundation for deciding whether to extract services later.

## 19. Steps to Migrate from Package-by-Layer to Package-by-Context

You do not have to rewrite the entire application. You can migrate incrementally:

### Step 1: Map Bounded Contexts

List business capabilities, terms, aggregates, and owned data. Identify contexts and the relationships between them.

### Step 2: Assign Existing Classes to Owners

For each controller, service, entity, and repository, identify the owning context. If a class serves multiple contexts, determine whether it holds multiple responsibilities or is a contract that truly needs to be shared.

### Step 3: Create Context-Level Packages

Create `sales`, `inventory`, `billing`, and `shipping` packages. Move classes according to ownership, keeping changes small and verifying the build/tests after each step.

### Step 4: Separate Contracts from Implementations

Identify types that need to be published. Create separate DTOs, interfaces, or event contracts. Keep entities, repository implementations, and internal policies in non-published packages.

### Step 5: Replace Cross-Imports with Contracts

Find direct dependencies between contexts. Replace them with appropriate APIs, ports/adapters, query contracts, or events. Do not merely rename packages while keeping the same coupling.

### Step 6: Align Dependency Direction Inside Contexts

Ensure adapters call application, application uses domain and ports, and infrastructure implements ports. Domain should not import frameworks or adapters.

### Step 7: Add Architecture Tests

Write ArchUnit or Spring Modulith verifications to lock down the new rules. Run them in CI and resolve remaining violations on a planned schedule.

### Step 8: Split Build Modules If Beneficial

Once the dependency graph stabilizes, consider Maven/Gradle modules or JPMS. Do not split before knowing the actual public APIs and dependencies.

### Step 9: Maintain Boundaries Through Code Reviews

Every new dependency between contexts should have a clear reason and contract. When adding a shared type, verify that semantics are truly identical and who owns changes.

## 20. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Splitting packages only by controller/service/repository | Domain boundaries are scattered | Place top-level packages by bounded context |
| Treating a package as a bounded context | Folder names do not reflect the real model | Establish ownership and Ubiquitous Language first |
| Letting contexts import each other's internal entities/repositories | Coupling to implementation and schema | Publish contracts/ports/events |
| Using `common` to collect every reused class | Shared kernel bloats and couples contexts | Share only concepts with truly identical semantics |
| Thinking subpackages inherit package-private access | Compile errors or unnecessarily making classes public | Remember each package is a separate namespace/access boundary |
| Assuming a `public` class is a controlled API | Other contexts can import implementations arbitrarily | Use JPMS, build modules, or architecture tests |
| Letting domain depend on Spring/JPA | Model becomes locked to a framework | Point abstractions and adapters in the right direction |
| Using DI to hide cross-dependencies | Runtime graph remains coupled | Inspect dependency graph and restrict contracts |
| Creating a Maven module for every aggregate | Complex build and fragmented dependencies | Split by bounded context/capability with clear ownership |
| Splitting into microservices just to organize folders | Increases distributed-system complexity | Start with a modular monolith |
| Having package rules without checking them in CI | Violations creep back over time | Add ArchUnit/Spring Modulith verification |
| Using one shared DTO across multiple contexts | Consumers become coupled to producer model | Create per-context contracts and mappings |

## 21. Practical Guidelines

When organizing Java packages by Bounded Context and preventing cross-dependencies, the team should keep in mind:

- **Define domain boundaries first.** Packages should only reflect clarified domain decisions.
- **Place contexts at the top package level.** Sales, Inventory, Billing, and Shipping should have recognizable ownership areas.
- **Organize layers inside each context.** API, application, domain, and infrastructure have distinct responsibilities.
- **Keep the domain independent of frameworks.** Domain should not depend on REST, JPA, brokers, or Spring.
- **Publish small contracts.** Other contexts should use only published APIs, DTOs, or events.
- **Do not share internal entities/repositories.** Use IDs, contracts, and ACLs when exchanging data.
- **Understand Java visibility accurately.** Package-private applies only within the exact same package; subpackages have no special privilege.
- **Use JPMS when module enforcement is needed.** `exports` publishes packages, `requires` declares dependencies, and `opens` is used selectively.
- **Verify dependencies with tools.** ArchUnit or Spring Modulith turn rules into automated checks.
- **Split build modules based on need.** Not every aggregate needs its own module or microservice.
- **Keep the Shared Kernel small.** Share only concepts with truly identical semantics and shared governance.
- **Do not confuse DI with dependency inversion.** Injecting an internal implementation of another context is still coupling.
- **Evolve incrementally.** Move packages, replace dependencies, and add rules in small slices.

Organizing packages by bounded context helps the codebase reflect how the business divides domains and owns rules. However, package names are only the first layer of representation. For boundaries to truly hold, the team needs to publish small contracts, keep implementations internal, control dependency direction, apply appropriate visibility/modules, and enforce architecture in CI. A modular monolith with model-independent contexts connected through clear contracts can evolve for a long time without needing to be split into separate deployable services.

## 22. Self-Check Questions

1. How does a Bounded Context differ from a Java package, Maven module, and JPMS module?
2. Why should ownership and Ubiquitous Language be clarified before organizing packages?
3. What are the pros and cons of package-by-layer versus package-by-context in a DDD application?
4. What are the responsibilities of the `api`, `application`, `domain`, and `infrastructure` packages?
5. Why should the domain model not depend on JPA, Spring, or HTTP clients?
6. How can another context use a contract without importing internal aggregates/repositories?
7. What are the limits of `package-private`, and why is a subpackage not considered the same package?
8. What roles do JPMS `requires`, `exports`, and `opens` play?
9. What dependency rules can ArchUnit verify?
10. How does Spring Modulith help verify application boundaries, and what are its limitations?
11. Why does DI not automatically eliminate cross-dependencies or circular dependencies?
12. How does a Shared Kernel differ from a general `common` package?
13. When should you extract a Maven/Gradle module or a microservice?
14. Choose a system with at least three bounded contexts and propose a Java package tree, public APIs, and rules to include in architecture tests.
