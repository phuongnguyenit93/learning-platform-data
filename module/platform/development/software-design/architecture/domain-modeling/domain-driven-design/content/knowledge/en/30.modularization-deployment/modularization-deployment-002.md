# Designing a Modular Monolith Aligned with Domain Boundaries

A modular monolith is deployed as a single unified application, yet internally it contains modules with clear responsibilities, data, and contracts. This organization suits businesses that want to keep the simplicity of a single deployment unit while preventing business areas from depending arbitrarily on one another.

In Domain-Driven Design (DDD), module boundaries should reflect how the organization understands and operates the business. Sales, Fulfillment, Billing, and Payment can be distinct models even when running together in one Java process. Each module owns its logic and data, exposes a small communication surface, and prevents other modules from directly accessing internal details.

A modular monolith is not delayed microservices. It is an architectural choice with its own value: simple deployment, fast internal calls, and the ability to use local transactions when appropriate, while still maintaining boundaries to evolve individual parts without tightly entangling the entire system. This lesson covers how to define modules by Bounded Context, design APIs and dependency direction, manage data and communication, verify boundaries with automated architecture tests, and evolve the application according to real needs.

## 1. What is a modular monolith?

### 1.1. One deployment unit, multiple bounded modules

A modular monolith typically has:

- A main application started and deployed as a single unit.
- Multiple internal modules representing business capabilities or models.
- Deliberately published internal APIs between modules.
- Clear ownership over logic and data.
- Dependency rules preventing arbitrary access to another module's implementation.

For example, an e-commerce platform can run in a single Spring Boot process:

~~~text
Commerce Application
|
+-- Sales
|   +-- Domain
|   +-- Application
|   +-- Infrastructure
|   +-- Public API
|
+-- Fulfillment
|   +-- Domain
|   +-- Application
|   +-- Infrastructure
|   +-- Public API
|
+-- Billing
|   +-- Domain
|   +-- Application
|   +-- Infrastructure
|   +-- Public API
|
+-- Payment
    +-- Domain
    +-- Application
    +-- Infrastructure
    +-- Public API
~~~

Modules can be packaged into a single artifact or compiled from multiple build modules while still running as one application. The number of JARs does not determine whether a system is a modular monolith; what matters is whether dependency boundaries and ownership are enforced.

### 1.2. Distinguishing a modular monolith from an arbitrary monolith

A codebase with many packages does not automatically have a modular architecture.

A monolith lacking boundaries typically has:
- Any package calling another package's repository.
- Entities shared widely across the codebase.
- Modules depending on each other's internal implementations.
- A small change requiring edits across many unrelated parts.
- No rules verifying dependencies.

A modular monolith has:
- Well-defined public APIs.
- Hidden implementations.
- Data with module owners.
- Communication over stable contracts.
- Automated dependency verification.
- Each module understandable and modifiable within its scope of responsibility.

### 1.3. A modular monolith can still have a single database

An application may use the same database server or a single physical database. That does not mean every module has permission to read and write every table.

You can use separate schemas per module, or use table conventions and access permissions to express ownership. Logical boundaries must exist even when storage infrastructure is shared.

## 2. Why organize modules along domain boundaries?

### 2.1. Reduce coupling between business capabilities

When Sales needs to confirm an order, it should not know how Fulfillment allocates inventory or how Billing generates documents. Sales only needs to publish that the order has been confirmed through an appropriate contract.

If Sales directly calls internal repositories of Fulfillment and Billing, models become coupled to each other's storage structures and lifecycles. When Fulfillment changes how picking tasks are stored, Sales may have to change even though sales rules have not changed.

### 2.2. Preserve distinct languages per Bounded Context

DDD allows the same word to have different meanings in different Bounded Contexts.

For example:
- SalesOrder is the commercial commitment with the buyer.
- FulfillmentOrder is the work of picking and delivering goods.
- Invoice is the accounting document.
- Payment is the status and history of money processing.

Do not force these concepts to share a single Order Entity simply because they relate to the same transaction.

### 2.3. Create a controlled evolution path

A module with clear contracts can change internally with minimal impact on consumers. If a capability later needs independent deployment, the module API and event contracts already serve as a starting point for extraction.

However, future extractability is a secondary benefit. Do not design every module as a future microservice if doing so complicates the code today.

### 2.4. Improve understandability and testability

When responsibilities are grouped by business capability:
- Domain tests focus on the module's invariants.
- Integration tests focus on the module's adapters and persistence.
- Architecture tests verify dependencies between modules.
- Developers can locate logic by business area instead of navigating across global technical packages.

## 3. Distinguishing Bounded Context, module, and deployable

These concepts are related but not synonymous.

| Concept | Question answered | Example |
|---|---|---|
| Bounded Context | Which model and language have consistent meaning? | Sales Context |
| Application module | Which part of the code owns a specific capability and contract? | sales module |
| Build module | What is the unit of compilation and dependency management? | Gradle subproject sales |
| Deployable | Which component is packaged and deployed independently? | commerce-app.jar |

### 3.1. Bounded Contexts are usually a good basis for dividing modules

If Sales and Fulfillment have different models, rules, and responsible teams, creating two separate application modules usually helps keep boundaries clear.

One Bounded Context may require multiple build modules for technical reasons, such as sales-api, sales-domain, and sales-infrastructure. Conversely, a build module is not automatically a Bounded Context if it contains unrelated business models.

### 3.2. Do not divide modules solely by system-wide technical layers

A structure like:

~~~text
com.example
    controller
    service
    repository
    entity
~~~

can force a single use case across multiple global packages and obscure business boundaries. Developers looking for Sales functionality have to search separately across controller, service, repository, and entity.

A capability-oriented structure is usually easier to understand:

~~~text
com.example.commerce
    sales
        api
        application
        domain
        infrastructure
    fulfillment
        api
        application
        domain
        infrastructure
    billing
        api
        application
        domain
        infrastructure
~~~

This is a reference organization; a small module does not need to create every package if it has no corresponding content.

### 3.3. A module does not have to be a microservice

A module is a boundary for code organization and ownership. A microservice is an independent deployment/operational unit with network communication and the distributed concerns that accompany it.

There can be multiple modules in one service. A large Bounded Context can also be deployed as multiple components. Do not infer deployment topology solely from package names.

## 4. Identifying module boundaries

### 4.1. Start from business capabilities and responsibilities

Ask:
- What business capability is provided?
- Who is responsible for the rules and outcomes?
- Which data shares the same lifecycle?
- Which changes typically occur together?
- Which models must be protected from the language of other models?

For example, a commerce platform might have:
- Catalog: manages product information and sellability.
- Sales: manages commercial commitments.
- Fulfillment: manages order fulfillment and delivery.
- Billing: manages invoices and adjustments.
- Payment: manages authorization, capture, and refunds.
- Customer: manages customer profiles.

Names and scopes must be confirmed through business understanding rather than using the list of database tables as the sole source.

### 4.2. Use a Context Map to view relationships

A Context Map shows how Bounded Contexts interact and depend on one another.

~~~text
Catalog
   |
   | Product information / Published Language
   v
Sales
   |
   | SalesOrderConfirmed
   +---------------------> Fulfillment
   |
   +---------------------> Billing

Payment <----------------> Sales
       PaymentAuthorized / PaymentFailed

Fulfillment ----------------> Sales
             DeliveryCompleted
~~~

This diagram is merely an illustrative hypothesis. Event direction and synchronous versus asynchronous choices must follow actual workflows and each team's ownership.

### 4.3. Do not create a module for every Entity

An Entity or table does not automatically need a module. Objects that serve the same model and share responsibility for invariants can belong to one module.

For example, OrderLine usually belongs to the SalesOrder Aggregate in Sales and does not need a separate OrderLine module.

### 4.4. Avoid overly broad shared modules

A common or shared module can be useful for a few stable technical primitives, but if it contains Customer, Order, Product, Money, and business services used everywhere, it can become a hub of coupling.

Only share concepts that truly have the same semantics and are managed jointly. If the same word has different meanings across contexts, keep separate types and translate at boundaries.

## 5. Designing module structure in Java

### 5.1. Package structure by capability

Example:

~~~text
src/main/java/com/acme/commerce
    CommerceApplication.java

    sales
        api
            SalesOrderCommands.java
            SalesOrderQueries.java
            SalesOrderConfirmed.java
        application
            ConfirmSalesOrderHandler.java
            GetSalesOrderSummaryHandler.java
        domain
            SalesOrder.java
            SalesOrderId.java
            SalesOrderLine.java
            Money.java
            SalesOrderRepository.java
        infrastructure
            JpaSalesOrderRepository.java
            SalesOrderEntity.java

    fulfillment
        api
            FulfillmentCommands.java
            DeliveryCompleted.java
        application
        domain
        infrastructure

    billing
        api
        application
        domain
        infrastructure
~~~

The api, application, domain, and infrastructure packages represent the internal division of each module. The public API should not expose classes in domain or infrastructure if consumers do not need to know about them.

### 5.2. Distinguish public API from implementation

A module can publish:
- Command or query requests/responses.
- Interfaces or facades to invoke use cases.
- Integration events and schemas.
- ID types or Value Objects only when they genuinely belong to the contract.

Should be kept internal:
- JPA Entities.
- Spring Data Repositories.
- Internal Aggregate Roots.
- Database mappings.
- Internal domain services.
- Helpers and factories serving only the implementation.

Example public API:

~~~java
package com.acme.commerce.sales.api;

public interface SalesOrderCommands {
    ConfirmationResult confirm(ConfirmSalesOrder command);
}

public record ConfirmSalesOrder(
    String salesOrderId,
    String buyerId
) {
}

public record ConfirmationResult(
    String salesOrderId,
    String status
) {
}
~~~

Consumers depend on this contract. They do not need to know that Sales uses Hibernate, which tables exist, or how the Aggregate is structured.

### 5.3. Do not return Entities across module boundaries

Do not expose a repository returning the SalesOrder domain object if SalesOrder and SalesOrderId are internal types that consumers should not use.

Instead, the module API can return DTOs or stable result types. If a consumer needs a behavior, publish a command/query facade. If information is needed for a read model, publish an appropriate query contract.

### 5.4. A small API gives the module freedom to change

An overly broad public API turns every internal class into an implicit contract. Expose only the operations consumers genuinely need.

When the implementation needs to change, the module can replace repositories, ORM mappings, or Aggregate structure without modifying consumers as long as the contract stays unchanged.

## 6. Dependency rules between modules

### 6.1. Dependencies must go through the public API

Suppose Billing needs to know which Sales Orders have been confirmed. Billing can consume an integration event published by Sales or call a query contract if synchronous data is needed.

Billing should not import sales.infrastructure.JpaSalesOrderRepository or directly read sales.domain.SalesOrder.

A simple rule:

~~~text
billing.application
        |
        v
sales.api

Not allowed:
billing.infrastructure
        |
        v
sales.infrastructure
sales.domain
~~~

A consumer module having a compile-time dependency on the provider's API is acceptable. Depending on internal implementations weakens the boundary.

### 6.2. Limit circular dependencies

If Sales calls Billing, Billing calls Fulfillment, and Fulfillment calls Sales to complete an operation, the system may have a dependency cycle.

Circular dependencies make it hard to determine:
- Who initiates the workflow.
- Who owns the decision.
- Which change can evolve independently in code.
- How many modules tests must instantiate.

Consider an application orchestrator, process manager, or event-driven workflow. If two modules repeatedly call each other bidirectionally because they share ownership of an invariant, the boundary may be misplaced and need re-exploration.

### 6.3. Place abstractions where contract ownership resides

Not every interface belongs in a common module. If Sales publishes an API, Sales owns the meaning and version of that API. Consumers use the published contract.

If a use case needs a consumer-defined port to invert dependencies, placing the port on the side owning the use-case policy can be appropriate. Distinguish cross-context module APIs from internal ports in hexagonal architecture.

### 6.4. Avoid shared mutable state

Do not share a mutable singleton or a domain object for multiple modules to mutate together. Each module must control state belonging to its model.

Data can be exchanged via immutable DTOs, commands, or events. When an update is needed, the consumer sends a request through the owner's API.

## 7. Data and database ownership

### 7.1. Each module owns its business data

For example:
- Sales owns sales_order, sales_order_line.
- Fulfillment owns fulfillment_order, delivery_attempt.
- Billing owns invoice, invoice_line.
- Payment owns payment, payment_transaction.

Other modules must not update these tables directly. If Billing needs order data, it obtains it via APIs/events or stores an appropriate projection/snapshot.

### 7.2. Shared database does not mean shared ownership

A single physical database can be used due to operational cost or transaction needs. Yet you should maintain:
- Clear schemas or namespaces per module when feasible.
- Repository access restricted to the owning module.
- Migrations with a clear owner.
- Cross-module queries through contracts or read models.
- No reliance on column names or internal joins of another module.

A cross-schema join query may be convenient, but if it becomes an official access path, it creates coupling to storage structure. Consider a read model or query contract supported by the owner.

### 7.3. Avoid updating another module's tables

Example of what not to do:

~~~java
@Repository
class BillingOrderLookup {
    @Query("update SalesOrderEntity o set o.invoiced = true where o.id = :id")
    void markSalesOrderInvoiced(UUID id);
}
~~~

Billing is modifying Sales's internal state. Instead, Billing should publish InvoiceIssued or call a public command on Sales if Sales has behavior to perform upon receiving invoice information.

### 7.4. Cross-module foreign keys require careful consideration

Foreign keys across schemas can enforce integrity at the database level, yet they also create storage-level coupling and migration ordering constraints. In a modular monolith, they are not strictly forbidden, but they must be a deliberate decision.

If modules need independent schemas and lifecycles, storing reference IDs and validating through contracts is usually more suitable. Do not use cascade deletes across ownership boundaries.

### 7.5. Repositories belong to the module owning the Aggregate

A Repository is an abstraction of the domain/application module owning the Aggregate. Its JPA implementation resides in infrastructure within the same module.

Other modules should not inject internal repositories to look up or modify Aggregates. They should use the public API or published data.

## 8. Synchronous communication between modules

### 8.1. Use a module facade for synchronous commands or queries

When the caller needs an immediate result, it can invoke the public API within the same process.

~~~java
public interface CustomerQueries {
    CustomerSummary findSummary(CustomerId customerId);
}

public record CustomerSummary(
    String customerId,
    String displayName,
    boolean active
) {
}
~~~

Sales can use CustomerQueries to check or retrieve a snapshot of information needed for the use case. This API does not return the internal Customer Aggregate.

### 8.2. Distinguish commands and queries

- A Command asks the owner to perform an action.
- A Query asks the owner to provide information.
- An Event notifies what has happened.

Do not use a generic updateEverything method for all three purposes. Names and data types should reflect intent.

### 8.3. Do not call another module just to avoid owning data

If Sales repeatedly calls Customer to check many attributes in every behavior, determine which policies actually belong to Sales and which data needs a snapshot.

You can store BuyerId, eligibility status at transaction time, or a snapshot permitted by policy. Do not copy the entire Customer Aggregate into Sales.

### 8.4. Avoid long call chains

A synchronous request passing through Sales → Customer → Catalog → Pricing → Inventory → Payment can become a distributed monolith even when everything runs in one JVM. Latency and failure propagation still accumulate.

Identify which data the use case needs, which module owns the decision, and which parts can be handled via workflows/events. If call chains are long and frequently change together, review boundaries or create an explicit application orchestrator.

## 9. Asynchronous communication with Domain Events and Integration Events

### 9.1. Events announce what has happened

When Sales confirms an order, it can publish SalesOrderConfirmed. Fulfillment receives the message and creates fulfillment work.

~~~java
public record SalesOrderConfirmed(
    UUID eventId,
    String salesOrderId,
    String buyerId,
    Instant occurredAt,
    int schemaVersion
) {
}
~~~

Events should contain data needed by consumers and stable identifiers. Do not send JPA Entities or entire object graphs directly.

### 9.2. Distinguish Domain Events and Integration Events

A Domain Event describes something happening inside a module's model. An Integration Event is a contract published for other modules or external systems.

Not every Domain Event needs to be published. A module can translate Domain Events into Integration Events through an application/integration layer to control schema and data.

### 9.3. Use Transactional Outbox when reliable event delivery is needed

If a module saves an Aggregate and then publishes an event directly, these can happen:
- The database commit succeeds, but broker publishing fails.
- The event is published, but the database rolls back.

Transactional Outbox writes the Aggregate changes and the outbox message in the same transaction. A publisher reads the outbox and sends the message after commit.

~~~text
Application command
       |
       v
Module transaction
   |             |
   v             v
Aggregate      Outbox row
   |             |
   +---- commit -+
                 |
                 v
          Outbox publisher
                 |
                 v
              Broker
~~~

Consumers must handle duplicate messages safely because the publisher may resend when uncertain whether the broker received the message.

### 9.4. Eventual consistency requires meaningful states

When Sales has confirmed an order but Fulfillment has not yet received the event, the states "sales confirmed" and "fulfillment not yet created" can coexist briefly.

Do not assume every module updates instantaneously. If users need to track progress, the model should express states such as FulfillmentPending, FulfillmentCreated, or an appropriate composite projection.

### 9.5. Use a Process Manager when a workflow has multiple steps

If a workflow coordinates Sales, Payment, Fulfillment, and Billing with retries, timeouts, or compensation, a Process Manager can track progress.

Do not put the entire workflow into one giant Aggregate. The Process Manager holds orchestration state; each module still owns its Aggregates and domain decisions.

## 10. Transactions and consistency in a modular monolith

### 10.1. Transactions within a module

A local transaction should surround changes needed to protect the module's invariants. For example, Sales confirms SalesOrder and writes to the outbox in the same transaction.

This is the natural boundary for maintaining strong consistency.

### 10.2. Cross-module transactions are possible, but coupling must be understood

Because modules run in the same process and may use the same database, an application service can call multiple modules within one transaction. This can make sense when a business rule genuinely requires atomicity and the modules sit within an acceptable operational boundary.

However, cross-module transactions create dependencies on schema, call order, rollback, and locks. If used routinely to keep independent models synchronized, boundaries may exist only at the package level.

Prefer transactions scoped to the Aggregate/module owner. Only expand transactions when consistency requirements are clearly defined and the coupling cost is acceptable.

### 10.3. Do not confuse one JVM with one business transaction

Running in the same process does not mean every action must commit together. Bounded Contexts can have distinct lifecycles and rules even when deployed together.

For example:
1. Sales confirms the order.
2. Payment performs authorization.
3. Fulfillment allocates inventory.
4. Billing issues an invoice per policy.

If step 3 fails, the workflow must determine whether the order waits, retries, switches warehouses, or cancels/compensates. You do not necessarily roll back the entire Sales history just because Fulfillment is not yet complete.

### 10.4. Concurrency still exists in a modular monolith

A single JVM still has multiple requests, threads, and workers. Modules can contend for the same data or resources.

Use optimistic locking, unique constraints, transaction isolation, or synchronization mechanisms suited to the invariants. Module boundaries do not automatically solve race conditions.

## 11. Example design of Sales and Fulfillment modules

### 11.1. Sales public contract

~~~java
package com.acme.commerce.sales.api;

public interface SalesOrderCommands {
    ConfirmationResult confirm(ConfirmSalesOrder command);
}

public record ConfirmSalesOrder(
    String salesOrderId,
    String buyerId
) {
}

public record ConfirmationResult(
    String salesOrderId,
    String status
) {
}
~~~

### 11.2. Sales internal implementation

~~~java
package com.acme.commerce.sales.application;

final class ConfirmSalesOrderHandler
    implements SalesOrderCommands {

    private final SalesOrderRepository orders;
    private final UnitOfWork unitOfWork;

    @Override
    public ConfirmationResult confirm(
        ConfirmSalesOrder command
    ) {
        SalesOrderId id =
            SalesOrderId.from(command.salesOrderId());

        SalesOrder order = orders.get(id);
        order.confirm(BuyerId.from(command.buyerId()));

        orders.save(order);
        unitOfWork.commit();

        return new ConfirmationResult(
            order.id().value(),
            order.status().name()
        );
    }
}
~~~

Repository, Aggregate, and UnitOfWork belong to Sales's implementation. Consumers only know the API and published results.

### 11.3. Fulfillment consuming the event

~~~java
package com.acme.commerce.fulfillment.application;

final class SalesOrderConfirmedHandler {

    private final FulfillmentOrderRepository orders;

    public void handle(SalesOrderConfirmed event) {
        if (orders.existsForSource(event.salesOrderId())) {
            return;
        }

        FulfillmentOrder order =
            FulfillmentOrder.createFrom(event);

        orders.save(order);
    }
}
~~~

In real implementations, separate exists-then-save checks can race when messages are delivered concurrently. A unique constraint on the source key and atomic duplicate handling are needed. If event deduplication is required, store the processed Event ID in the same transaction that updates the Aggregate.

### 11.4. Relationship between modules

~~~text
Caller
  |
  v
SalesOrderCommands (public API)
  |
  v
Sales Application
  |
  v
Sales Domain + Sales Repository
  |
  +---- Sales DB tables
  |
  +---- Outbox: SalesOrderConfirmed
                 |
                 v
          Local event dispatcher
                 |
                 v
       Fulfillment event handler
                 |
                 v
       Fulfillment Domain + Repository
                 |
                 +---- Fulfillment DB tables
~~~

Modules can share an internal broker or an in-process dispatcher. Regardless of the message delivery mechanism chosen, consumers must still rely on contracts and handle duplicates safely.

## 12. Choosing a build structure: packages, Maven, Gradle, and JPMS

### 12.1. Start with package boundaries if the project is small

For a small codebase, module-oriented packages and architecture tests may be enough. There is no need to split into many build projects before complex dependency management needs arise.

Advantages:
- Simple build configuration.
- Fast refactoring.
- Little boilerplate.
- Ability to test boundaries before locking them with a module system.

The drawback is that the compiler by default does not prevent all package access unless package structure and visibility are carefully designed.

### 12.2. Use Maven or Gradle subprojects when compile-time boundaries are needed

You can split:

~~~text
commerce
    commerce-app
    sales-api
    sales-impl
    fulfillment-api
    fulfillment-impl
    billing-api
    billing-impl
~~~

commerce-app wires the modules together. sales-impl can depend on sales-api; consumers depend on APIs rather than implementations when the build structure allows.

Splitting build modules increases configuration time and dependency management overhead. Do this only when it clearly helps enforce ownership or build independence.

### 12.3. Java Platform Module System (JPMS)

JPMS provides module-info.java, exports, and requires to control module dependencies and package visibility at the Java module level.

Example:

~~~java
module com.acme.commerce.sales {
    exports com.acme.commerce.sales.api;
}
~~~

Unexported packages cannot be accessed by other modules under standard JPMS rules. You also need to understand framework reflection requirements such as Spring/JPA and configure opens if necessary.

JPMS does not design Bounded Contexts for you. It is a language/runtime boundary enforcement mechanism; the domain model must still be designed first.

### 12.4. Spring Modulith and supporting tools

Spring Modulith can help define application modules by package, verify dependencies, and support certain module/event tests. This is an option when the project uses Spring and wants matching conventions/tooling.

Tools do not replace business decisions. A package recognized as a module by a tool is not necessarily the right Bounded Context.

## 13. Verifying architecture with automated tests

### 13.1. Architectural rules to enforce

Example rules:
- sales does not depend on fulfillment.infrastructure.
- billing does not access sales.domain.
- Every module only exposes its api package.
- No dependency cycles between modules.
- Domain does not depend on Spring MVC or JPA.
- Infrastructure can depend on domain/application, but domain does not depend on infrastructure.

Encode these rules as tests so violations surface immediately in CI.

### 13.2. Example with ArchUnit

~~~java
@AnalyzeClasses(packages = "com.acme.commerce")
class ModuleBoundaryTest {

    @ArchTest
    static final ArchRule domainDoesNotDependOnInfrastructure =
        noClasses()
            .that().resideInAnyPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..infrastructure..");

    @ArchTest
    static final ArchRule billingDoesNotAccessSalesInternals =
        noClasses()
            .that().resideInAPackage("..billing..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..sales.domain..",
                "..sales.infrastructure.."
            );
}
~~~

Package patterns should be adjusted to match the actual structure. The second test allows Billing to use sales.api while forbidding access to internal domain and infrastructure.

### 13.3. Checking module cycles

ArchUnit or suitable module tools can detect cycles between packages/modules. A cycle usually signals a need to review dependency direction or move a contract to the right owner.

Do not resolve cycles by pushing everything into common. Find the business reason causing two modules to depend on each other bidirectionally.

### 13.4. Testing modules independently

A module should be testable via:
- Unit tests for Entities, Value Objects, Aggregates, and Domain Services.
- Application tests for use cases.
- Integration tests for repositories and transactions.
- Contract tests for public APIs/events.
- Architecture tests for dependencies.

There is no need to boot the entire application for every test. Small tests give fast feedback and pinpoint where errors occur.

### 13.5. Architecture tests do not prove the business model is right

A project can pass every dependency test and still divide modules poorly. For example, Sales and Fulfillment might not depend on each other's internal code yet still share an ambiguous Order model.

Architecture tests protect structural rules. Domain tests and business discussions verify semantics. Both are needed.

## 14. UI integration and composition layer

### 14.1. Controllers should live in the module owning the use case or a composition layer

REST controllers can live in the Sales module if the endpoint belongs to Sales. An internal API gateway/composition layer can aggregate data from multiple modules for a screen.

What matters is that controllers do not access other modules' internal repositories to assemble responses.

### 14.2. Composite read models need an owner

An Order Overview screen might need Sales status, Fulfillment progress, Invoice status, and Payment status. You can:
- Call synchronous query APIs.
- Use projections updated from events.
- Create a query module owning the composite read model.

If using projections, accept update lag and display when the data was last updated if the business requires it.

### 14.3. Do not let the UI become the rule orchestrator

The UI can call multiple modules, yet rules such as "ship only after the order is confirmed and payment is eligible" must be protected at the application/domain boundary. Do not rely on the frontend calling APIs in the right order to uphold invariants.

## 15. Operating and deploying a modular monolith

### 15.1. One deployable still needs per-module observability

Even when deploying a single artifact, logs and metrics should carry the module/context name, correlation ID, and relevant use-case details.

This helps determine whether an error originated in Sales, Billing, or Fulfillment without splitting processes.

### 15.2. Configuration should have clear namespaces

For example:
- sales.*
- fulfillment.*
- billing.*
- payment.*

Do not let all modules read and write a vague shared configuration set. External secrets and credentials must be managed according to usage permissions.

### 15.3. Database migrations need ordering and ownership

If multiple modules share a database, each migration should belong to its module owner and have a clear version. A single deployment may run multiple migrations, yet compatibility ordering between the application version and schema must be ensured.

Use the expand–migrate–contract strategy when schema changes affect old code or consumers.

### 15.4. One module's error can impact the entire application

Because modules run in the same process, severe errors, deadlocks, memory leaks, or thread exhaustion can affect the whole application. Logical boundaries are not fault-isolation boundaries like separate processes.

Set timeouts on external calls, resource limits, proper exception handling, and appropriate monitoring. Do not turn expected business errors into exceptions that crash requests or workers unnecessarily.

## 16. When is a modular monolith suitable and when should services be extracted?

### 16.1. A modular monolith is suitable when

- The team wants to keep a single, simple deployment unit.
- Modules need frequent, low-latency communication.
- Operational scale does not yet require scaling individual capabilities independently.
- The team can align on a release schedule.
- Business boundaries can be identified, yet there is no strong reason to split processes.
- You want to minimize distributed operational overhead.

### 16.2. Consider extracting a service when concrete needs exist

A module may need separate deployment when:
- There are markedly different scaling requirements.
- There are separate security or network isolation requirements.
- The owning team needs frequent independent releases.
- There are distinct technology or runtime requirements.
- Load levels and failure profiles demand fault isolation.
- Contracts and data are clear enough to bear distributed costs.

Do not split solely because a module already has its own package or a large line count.

### 16.3. Extracting a service introduces new costs

After splitting processes, you must address:
- Network timeouts and retries.
- Partial failures.
- Event delivery and deduplication.
- Data ownership and replication.
- Cross-service observability.
- Deployment/version compatibility.
- Eventual consistency and compensation.
- Service-to-service communication security.

If these independent characteristics are not yet needed, a modular monolith can be the more economical choice.

### 16.4. Good boundaries enable selective extraction

When module APIs are small, data has an owner, and event contracts are clear, a single module can be extracted without rewriting the entire system. Yet before extracting, inspect all hidden dependencies: shared tables, cross-module transactions, static singletons, shared caches, and synchronous call chains.

## 17. Roadmap for building or migrating to a modular monolith

### 17.1. Step 1 — map capabilities and models

Run workshops to identify:
- Business capabilities.
- Bounded Contexts.
- Important Aggregates and invariants.
- Owned data.
- Context Map and integration relationships.

Do not start by dividing packages according to team count or database tables.

### 17.2. Step 2 — choose a valuable slice

Pick a capability with a relatively clear boundary, such as Billing or Catalog. Define its API, implementation, and owned data.

Avoid moving all code at once. A small slice validates conventions and uncovers hidden dependencies.

### 17.3. Step 3 — create a public API and close off the implementation

Route use cases through facades/contracts. Switch consumers to the API instead of calling internal repositories or Entities.

Keep temporary compatibility adapters if needed, but document when and under what conditions they will be removed.

### 17.4. Step 4 — control data and transactions

Identify the owning module for each table. If schemas must be separated, use controlled migrations. Eliminate cross-module write paths and replace them with command/event/query contracts.

Do not change consistency semantics silently. When moving from a shared transaction to an event-driven workflow, define intermediate states and compensating actions.

### 17.5. Step 5 — add architecture tests

Put dependency rules into CI:
- Forbid cycles.
- Forbid accessing internal packages.
- Forbid domain depending on frameworks.
- Verify public APIs.
- Verify module ownership if tooling supports it.

When an architecture test fails, fix the dependency at the source instead of adding exceptions for every case.

### 17.6. Step 6 — measure and adjust

Track:
- Number of inter-module dependencies.
- Number of circular dependencies.
- Number of data accesses outside the owner.
- Call chain length.
- Build/test duration.
- Frequency of concurrent changes.
- Integration errors and event latency.

If a module becomes a hub of coupling, revisit its boundaries or API.

## 18. Common mistakes

### Just creating packages and calling it a modular monolith

If modules still access each other's repositories and Entities, boundaries exist only on diagrams.

### Dividing by technical layers instead of capabilities

Global controller/service/repository packages scatter a capability's logic. Organizing by business module makes ownership clearer.

### Creating a common module containing the entire domain

A shared domain model strips contexts of their distinct languages and creates hard-to-untangle coupling. Only share concepts with genuinely shared semantics.

### Public API returning Entities or repositories

Consumers become coupled to internal structure. Publish intentional command/query/event contracts and DTOs.

### Using cross-module transactions for every workflow

This weakens boundaries and increases lock coupling. Strong transactions should only be used when consistency requirements demand and accept them.

### Making all communication asynchronous

Events are not a good choice for every operation. If the caller needs an immediate result and the action belongs to a clear owner, a synchronous module facade can be simpler.

### Making all communication synchronous

Long call chains create coupling and failure propagation. Workflows with independent lifecycles may suit events and process managers.

### Sharing tables because of sharing a database

Sharing a database does not mean all modules jointly own the data. Establish clear owners and read/write APIs.

### Splitting into microservices too early

Splitting processes before understanding models and contracts forces the team to solve networking, consistency, and operations while business boundaries are still blurry.

### Failing to verify dependencies automatically

Conventions in documentation erode over time. Use architecture tests or a module system to turn rules into CI checks.

### Thinking module boundaries guarantee fault isolation

Modules in the same JVM share a process, heap, and resources. A severe failure can still affect the entire application.

## 19. Practical exercise: organizing a modular monolith for a commerce platform

An existing system has global packages controller, service, repository, and entity. Some services call each other's repositories. Every feature shares the Order Entity and the orders table.

Business capabilities:
- Catalog manages products.
- Sales manages purchase commitments.
- Fulfillment manages warehouse and delivery.
- Billing manages invoices.
- Payment manages payment transactions.

Perform the following:

1. Draw a Context Map and identify the owner for each model.
2. Propose a module-oriented package structure.
3. Define the public API of each module.
4. List classes to keep internal, such as JPA Entities and repositories.
5. Identify dependency directions and existing cycles.
6. Choose which data to exchange via commands, queries, or events.
7. Design transaction boundaries and an outbox for Sales.
8. Propose how to organize schema/table ownership.
9. Write an architecture test preventing Billing from accessing Sales internals.
10. Plan a migration roadmap for one module using Expand–Migrate–Contract.
11. Evaluate which criteria could justify extracting Fulfillment into a separate service in the future.

### 19.1. Suggested module map

| Module | Typical Aggregate | Owned data | Published contracts |
|---|---|---|---|
| Catalog | Product | Product, ProductVariant | ProductPublished |
| Sales | SalesOrder | SalesOrder, SalesOrderLine | SalesOrderConfirmed |
| Fulfillment | FulfillmentOrder | FulfillmentOrder, DeliveryAttempt | DeliveryCompleted |
| Billing | Invoice | Invoice, CreditNote | InvoiceIssued |
| Payment | Payment | Payment, PaymentTransaction | PaymentAuthorized, PaymentFailed |

This is a starting point for discussion. A real system may need additional modules or different scopes depending on capabilities and ownership.

## 20. Checklist for designing a modular monolith aligned with domain boundaries

Before considering an application a well-bounded modular monolith, verify:

- Modules reflect meaningful capabilities or Bounded Contexts.
- Each module has clear responsibilities and an owner.
- Public APIs are small and deliberately published.
- Internal Entities, Aggregates, repositories, and mappings are not exposed arbitrarily.
- Dependencies go through APIs or integration contracts.
- There are no unexplained dependency cycles.
- Domain does not depend on infrastructure/frameworks.
- Data has clear module owners.
- Other modules' tables are not updated directly.
- Cross-module queries have appropriate contracts or read models.
- Commands, queries, and events are clearly distinguished.
- Events have schema versions and consumers handle duplicates.
- Outbox is used when consistent data and event writes are needed.
- Transaction boundaries reflect invariants and consistency requirements.
- Eventual consistency has intermediate states and observability.
- Architecture tests run in CI.
- Domain and integration tests verify behavior at the right boundaries.
- Configuration, migrations, and observability have namespaces/owners.
- Service extraction decisions are based on concrete scaling, isolation, and ownership needs.
- Migration paths include expand, migrate, reconcile, and contract steps.

## Conclusion

Designing a modular monolith aligned with domain boundaries starts by identifying genuinely distinct business models and responsibilities. Each module owns its logic and data, publishes a small API, and lets other modules interact through clear contracts. Bounded Contexts shape the language and model; modules organize code and dependencies; deployables determine operational units.

A good modular monolith preserves the simplicity of unified deployment while protecting internal boundaries. That requires verifiable dependency rules, owned data, transactions matched to invariants, and deliberately designed events. When needs change, clear boundaries let the team evolve modules or extract services selectively without restarting the entire architecture.
