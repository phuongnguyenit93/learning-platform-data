# Can a Bounded Context Exist Inside a Monolith

In Domain-Driven Design (DDD), a **Bounded Context** is a boundary within which a domain model and ubiquitous language have consistent meaning. This boundary determines which concepts are used, which rules apply, and which team is responsible for maintaining the model. It is not required to align with process, server, or deployment unit boundaries.

Therefore, a system can contain multiple Bounded Contexts inside a single monolithic application (monolith). Each context still has its own model, terminology, behavior, data ownership, and integration interface. The application is simply packaged and deployed as a single unit. This organization style is often called a **Modular Monolith** when modules are separated with clear boundaries.

The key point is separating two decisions: dividing the system by business model and dividing the system into deployment processes. DDD helps identify model boundaries; deployment architecture decides the runtime boundaries suitable for operational needs.

## 1. A Bounded Context is a model boundary, not a server boundary

A Bounded Context answers the question: "Which model and language are valid within this scope?" It does not by itself answer the question: "Which server does this scope run on?"

For example, the word Customer can carry different meanings:

- In Customer Management, Customer is the customer profile, contact information, and profile status.
- In Sales, Customer can be the buyer associated with a quote or an order.
- In Support, Customer can be the subject of a support request and communication history.

These contexts can reside in the same JVM, yet they do not need to share a single Customer class. Each context maintains a model suited to its responsibilities.

A Bounded Context typically defines:

- A ubiquitous language and the meaning of terms.
- A domain model and business rules.
- Aggregates, Entities, Value Objects, and Domain Services belonging to the scope.
- Data ownership and data lifecycle.
- Public contracts for other contexts to interact with.
- The team or role responsible for evolving the model.

This boundary exists at the conceptual and design level even when the entire application is compiled into a single artifact.

## 2. Distinguishing three types of boundaries

When designing a system, it is necessary to distinguish model boundaries, code module boundaries, and deployment boundaries.

| Boundary type | Question | Example |
| --- | --- | --- |
| Bounded Context | Which model and language have meaning within this scope? | Sales, Inventory, Payment |
| Code module | Which source code is allowed to directly access which source code? | Package sales only uses the public API of inventory |
| Deployment unit | Which components are built, released, and run together? | A single Spring Boot application |

The three boundaries can coincide, though they do not have to. One Bounded Context may consist of multiple technical modules; multiple contexts may be deployed in one application; or one context may be split into multiple processes for scaling and operational reasons.

You should not infer the number of microservices from the number of Bounded Contexts. Having eight contexts does not mean the system must have eight independent services.

## 3. Example: multiple Bounded Contexts in an e-commerce system

Suppose an online store needs to manage customers, orders, inventory, payments, and shipping. After business analysis, the team identifies the contexts:

| Bounded Context | Primary responsibility | Typical models |
| --- | --- | --- |
| Customer Management | Customer profile and status | CustomerProfile, ContactInformation |
| Sales | Quotes, shopping carts, and orders | Quote, SalesOrder, OrderLine |
| Inventory | Stock and reservations | StockItem, Reservation, AvailableQuantity |
| Payment | Authorization, capture, and refunds | Payment, Authorization, Refund |
| Fulfillment | Picking, packing, and shipping | Shipment, Package, Delivery |

All of them can run inside one application:

~~~mermaid
flowchart TB
    UI["Web / Mobile / Admin"] --> APP["Single monolithic application"]
    subgraph MONO["Single deployment unit"]
        C["Customer Management"]
        S["Sales"]
        I["Inventory"]
        P["Payment"]
        F["Fulfillment"]
        S -->|"Internal API / command"| I
        S -->|"Internal API / command"| P
        P -->|"internal event"| S
        I -->|"internal event"| S
        S -->|"internal event"| F
        C -->|"contract / query"| S
    end
    APP --> MONO
~~~

The modules can be packaged in the same JAR file and run in the same Java process. Even so, Sales should not directly modify Inventory's internal tables or Aggregates. It sends requests through the contract that Inventory publishes.

## 4. A monolithic application does not mean a single domain model

A traditional monolith is often organized by shared technical layers:

~~~text
controllers/
services/
repositories/
entities/
~~~

This structure can cause concepts from multiple business areas to be placed together in a single model. A shared Customer or Order class easily accumulates fields and behavior from many places, while each context has a different meaning.

A modular monolith organizes source code by capability or Bounded Context:

~~~text
application/
  customer/
    api/
    application/
    domain/
    infrastructure/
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
  fulfillment/
    api/
    application/
    domain/
    infrastructure/
~~~

Each context can have its own controller, application service, domain model, and persistence adapter. The exact structure depends on the project; the goal is to make business boundaries visible in code.

## 5. Each context has its own model despite sharing a programming language

Modules may share Java, Spring, and certain technical libraries, yet that is no reason for them to share a business model.

Example:

~~~java
// In the Sales context
public record BuyerReference(UUID customerId, String displayName) {}

// In the Customer Management context
public final class CustomerProfile {
    private CustomerId id;
    private ContactInformation contactInformation;
    private CustomerStatus status;
}
~~~

BuyerReference contains the facts Sales needs to process a sales transaction. CustomerProfile is the profile-management model belonging to Customer Management. They may relate to the same customer, yet they have different responsibilities and lifecycles.

If Sales needs the display name at the time an order is placed, it can store an appropriate snapshot. When the customer profile changes, the snapshot on old orders does not necessarily have to change with it. This is a business choice of Sales, not a copy of the entire Customer Profile.

## 6. Designing the API module and internal parts

Each context should publish a small, stable API surface sufficient for other contexts to fulfill their needs. The remaining classes should be treated as internal details.

Example structure:

~~~text
inventory/
  api/
    InventoryReservation.java
    ReserveStock.java
    ReservationResult.java
  application/
    ReserveStockHandler.java
  domain/
    StockItem.java
    Reservation.java
    StockRepository.java
  infrastructure/
    JpaStockRepository.java
~~~

The public API can include:

~~~java
public interface InventoryReservation {
    ReservationResult reserve(ReserveStock command);
}

public record ReserveStock(
    UUID orderId,
    List<RequestedItem> items
) {}

public record ReservationResult(
    UUID reservationId,
    ReservationStatus status
) {}
~~~

Sales depends on inventory.api. It does not need to know whether Inventory uses JPA, how many tables exist, what the Aggregate is named, or how internal stock is calculated.

Entities, repository implementations, or persistence records should not be exposed in the public API. Contracts should reflect behaviors and facts permitted to be shared.

## 7. Preventing cross-module access to internal details

Boundaries only matter when the code actually respects them. If every package is public and every module can import any class, a modular monolith can quickly turn into a tightly coupled monolith.

Several rules can be applied:

- Only the api package or contract module is exposed to other contexts.
- Place internal implementations and domain objects in non-public packages when appropriate.
- Use the Java module system or build modules to restrict visibility if the project requires strong boundaries.
- Add architecture tests to detect invalid dependencies.
- Avoid importing repositories, ORM entities, and internal services from other contexts.
- Treat every public API as a contract whose compatibility must be managed.

Java package-private is useful for restricting classes within a package. For boundaries between large modules, you can split into Gradle/Maven modules or use JPMS. There is no need to apply every mechanism at once; choose a level of protection suited to the scale and risk.

## 8. Interaction between contexts in the same process

When contexts run in the same process, they can interact without HTTP or a network broker. One module can invoke another module's public interface or publish internal events.

Two common interaction styles:

**Synchronous calls through an internal API**

Sales calls InventoryReservation.reserve() and receives the result immediately. This approach fits when a use case needs the result to proceed or reject the operation.

**Asynchronous notifications through events**

Payment publishes PaymentAuthorized; Sales receives the event and updates order progress. This approach reduces temporal coupling on the call but requires handling duplicate events, ordering, and handler failures.

Running in the same process only reduces communication cost. It does not erase model boundaries. You should not directly call internal methods or share mutable objects across contexts just because they reside in the same JVM.

## 9. Calling an internal API differs from calling a microservice

An internal interface in a modular monolith can be called directly in Java:

~~~java
public final class PlaceOrderHandler {
    private final InventoryReservation inventory;

    public PlaceOrderHandler(InventoryReservation inventory) {
        this.inventory = inventory;
    }

    public PlaceOrderResult handle(PlaceOrder command) {
        ReservationResult result = inventory.reserve(
            new ReserveStock(command.orderId(), command.items())
        );

        if (result.status() != ReservationStatus.RESERVED) {
            return PlaceOrderResult.rejected("INVENTORY_UNAVAILABLE");
        }

        return PlaceOrderResult.accepted(result.reservationId());
    }
}
~~~

This is an in-process call with no network timeout or serialization. However, the API still needs to be clear and stable. When Inventory is later extracted into a separate service, an adapter can replace the direct call with HTTP or messaging while Sales keeps using the contract unchanged if the contract was well designed.

You should not try to simulate the entire microservice infrastructure inside a monolith. There is no need to add REST, network retries, or a broker if synchronous internal calls meet the requirements. Keep just enough abstraction to protect the boundary.

## 10. Domain Events and internal events between modules

A context can publish an event when a business fact occurs:

~~~java
public record InventoryReserved(
    UUID reservationId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

Sales can receive this event to continue confirming the order. In a monolith, events can be dispatched in-process. If an event is only published after the storage transaction commits, the mechanism ensuring ordering and failure handling must be clearly defined.

Distinction:

- Internal Domain Event: a fact within the context's own model.
- Integration Event: a contract published for other contexts or external systems.
- Application Event: a technical mechanism for delivering notifications within the same application.

A Domain Event can be translated into an Integration Event, yet it does not need to publish the internal object verbatim. An adapter should choose a payload and terminology suited to consumers.

## 11. Data ownership when sharing a database

Contexts in a monolith may share a single physical database for operational reasons. That does not mean all of them own every table.

Example:

| Table or data | Owning context | What other contexts are allowed to do |
| --- | --- | --- |
| customer_profiles | Customer Management | Read through a published API or projection |
| sales_orders | Sales | Use Sales API/query contracts |
| stock_items, reservations | Inventory | Send commands and receive results/events |
| payments, refunds | Payment | Use payment contracts |
| shipments | Fulfillment | Send requests and receive published statuses |

The essential rule is that only the owner may modify master data and protect its invariants. If Sales updates the reservations table directly, it bypasses Inventory's behavior and rules even though the database is on the same machine.

You can start with one database and separate schemas per context. As the system grows, the owner can separate schemas or databases without forcing every consumer to change if the API has been kept stable.

## 12. What are the trade-offs of sharing a physical database?

A shared database can provide:

- Simple initial deployment and operations.
- Shared backup, monitoring, and connection pool infrastructure.
- Executing certain ACID transactions within the same database when the business truly requires them.
- Lower operational cost compared to multiple independent databases.

Yet it also carries risks:

- Modules querying another context's tables directly.
- One context's migration accidentally breaking another context.
- A large transaction updating multiple data areas blurring ownership.
- Indexes, locks, and query load of one context impacting another.
- Shared data creating schema dependencies and hindering module extraction.

Mitigations include separate schemas, owner-scoped DB permissions where possible, owner-managed migrations, not exporting persistence entities, and code-level dependency checks.

## 13. Can a shared transaction span multiple contexts?

Because contexts run in the same application and may share the same database, a transaction can technically update data across multiple modules. However, you should not assume every cross-context use case needs a shared transaction.

First ask:

- Is there a business invariant that must hold immediately across all contexts?
- Which data actually needs to be written atomically?
- Can the rule be owned by a single context?
- Can intermediate states be tolerated and completed via events/a process manager?
- Would a shared transaction couple modules tightly to each other's schemas?

If the business requires an atomic decision on the same database, a shared transaction can be a reasonable choice. Yet the coordinating application service should still invoke public APIs/ports; it should not directly edit internal tables to achieve atomicity.

If the process can tolerate eventual consistency, use commands/events and a process manager. Then each context commits its own changes, while the overall process handles retries or compensation.

## 14. Example ordering flow in a modular monolith

Suppose a buyer places an order. Sales needs to reserve stock in Inventory and ask Payment to authorize payment. All three contexts run in one application:

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Sales
    participant I as Inventory
    participant P as Payment
    U->>S: PlaceOrder
    S->>I: reserve(order, items)
    I-->>S: ReservationResult
    alt Inventory available
        S->>P: authorize(order, amount)
        P-->>S: PaymentResult
        alt Payment authorized
            S->>S: Confirm order
            S-->>U: Order confirmed
        else Payment declined
            S->>I: release reservation
            S-->>U: Order rejected
        end
    else Inventory unavailable
        S-->>U: Order rejected
    end
~~~

The diagram illustrates a simple flow. If steps must be asynchronous or integrate with external providers, Sales can maintain a Process Manager and intermediate states. Even though contexts run in the same process, each context still protects its own Aggregates.

## 15. Do not share Aggregates or transaction objects across contexts

A dangerous practice is for Sales to obtain Inventory's internal StockItem object and modify it directly:

~~~java
// Do not do this: Sales manipulates Inventory's internal Aggregate.
StockItem item = inventoryRepository.findBySku(sku);
item.decreaseAvailableQuantity(quantity);
inventoryRepository.save(item);
~~~

Sales now knows Inventory's internal structure and rules. Whenever Inventory changes how available quantity is calculated or how reservations work, Sales must change as well.

Ask the owner to perform the behavior through its API:

~~~java
ReservationResult result = inventoryReservation.reserve(
    new ReserveStock(orderId, requestedItems)
);
~~~

Do not pass JPA entities, Hibernate proxies, mutable Aggregate Roots, or transaction-bound objects across boundaries. Use commands, query results, IDs, or clearly defined event contracts.

## 16. When to use synchronous APIs and when to use events?

| Need | Potentially suitable interaction | Note |
| --- | --- | --- |
| Need an immediate decision to return use-case outcome | Synchronous API/query/command | Has direct temporal and failure dependency |
| Notify about a fact that has occurred | Domain/Integration Event | Consumers must handle duplicates and failures |
| Update a read model or projection | Event handler | May have latency |
| Long-running process spanning multiple steps | Process Manager/Saga | Needs state persistence, retries, and compensation |
| Share stable lookup data | Query contract or projection | Needs clear owner and data freshness |

Do not choose events solely because the system has multiple modules. A simple synchronous call can be easier to understand if the flow needs an immediate result and does not create hard-to-control dependencies. Conversely, events fit when consumers do not need an immediate response or need to react independently.

## 17. A Modular Monolith still needs dependency management

A monolithic application can become a "big ball of mud" if every module calls every other module. Define dependency directions and verify them.

Example:

~~~text
sales
  -> customer.api
  -> inventory.api
  -> payment.api

inventory
  -> inventory.domain
  -> inventory.infrastructure

payment
  -> payment.domain
  -> payment.infrastructure
~~~

Sales must not import inventory.domain or inventory.infrastructure. It depends only on inventory.api. Inventory does not need to know the internal SalesOrder class; it receives a ReserveStock contract containing the necessary facts.

If bidirectional dependencies appear, review responsibilities and orchestration direction. A context may be doing too much, or an integration contract may be placed in the wrong location.

## 18. Testing module boundaries

A modular monolith needs to test both behavior and dependency structure:

- Domain unit tests for each context.
- Application tests verifying use cases and public contracts.
- Integration tests for persistence adapters and event handlers.
- Contract tests ensuring consumers use the API properly.
- Architecture tests detecting imports from internal packages of other contexts.
- End-to-end tests for flows spanning multiple contexts.

Example architectural rules to verify:

~~~text
sales.* may only depend on customer.api, inventory.api, and payment.api.
sales.* must not depend on inventory.domain or inventory.infrastructure.
No module may depend on persistence records of another module.
~~~

You can use architecture testing tools or dependency tests depending on the project. What matters is automating module rules so boundaries do not exist only in documentation.

## 19. Benefits of multiple Bounded Contexts in a Monolith

Combining DDD boundaries with a single deployment unit can provide:

- Separate business models without operating multiple services.
- Fast internal calls with no network hops for in-process interactions.
- A simpler build/deploy pipeline and operational observability.
- Easy refactoring and boundary experimentation before deciding to extract services.
- Ability to use ACID transactions within the same database when genuinely appropriate.
- Teams can develop along module and business responsibility lines.

This is a useful option when the domain already has distinct models, yet the organization does not yet need or is not ready to operate a distributed system.

## 20. Limitations and costs of a Modular Monolith

A modular monolith still has limitations:

- Modules share process resources and can impact each other's performance.
- A severe error in the process can bring down the entire application.
- You cannot scale Inventory independently without scaling the entire deployment unit.
- Releasing one module usually requires releasing the entire application.
- Sharing a database easily creates coupling if ownership is not protected.
- Module rules can erode if the codebase lacks verification mechanisms.

These limitations do not make a modular monolith a poor choice. They simply indicate when to consider splitting processes or services.

## 21. From Modular Monolith to Microservices

A well-designed modular monolith can establish the foundation to extract a Bounded Context into a service when practical reasons arise:

- A context needs independent scaling due to significantly different load.
- A team needs independent deployment with its own release cadence.
- A context has distinct security, compliance, or data residency requirements.
- Fault isolation or different operational technologies are needed.
- Part of the system requires a distinct availability level or operational model.

An extraction process can include:

1. Confirm the context has a clear model and responsibilities.
2. Identify the API/event contracts consumers are currently using.
3. Ensure consumers do not access internal databases or classes.
4. Separate data ownership and migration processes.
5. Replace direct-call adapters with HTTP or messaging adapters.
6. Define timeouts, retries, idempotency, observability, and failure handling.
7. Transition deployment and run contract/end-to-end tests.

When extracting, in-process Java calls become network communication. That introduces latency, timeouts, connection failures, serialization, versioning, and eventual consistency. Therefore, do not extract a service simply because a module already has its own package.

## 22. When should multiple contexts be kept in a monolith?

This can be an appropriate choice when:

- The system is small or medium-sized and a single deployment unit handles the load.
- Contexts can be logically separated without needing independent scaling yet.
- The team wants to avoid the operational overhead of a distributed system.
- Multiple use cases require shared transactions on the same database and the business permits that design.
- The organization lacks the observability, deployment, and incident-response capacity for many services.
- Business boundaries are clear, while operational boundaries do not yet require splitting.

Keep modules independent at the code, contract, and data-ownership levels. You can start with a single process, then split when concrete operational requirements emerge.

## 23. Signs a modular monolith is losing its boundaries

Revisit the design if:

- Multiple contexts share a single Entity with too many fields and states.
- Modules call each other's repositories or access each other's internal tables.
- A small change in Inventory forces Sales, Payment, and Fulfillment to modify unrelated code.
- A common package holds many shared business concepts that do not share the same semantics.
- Modules have circular dependencies or must initialize one another.
- One orchestrating transaction updates many internal tables without a clear owner.
- A single module cannot be tested without booting the entire system.
- Internal implementations cannot be changed without modifying consumers.

The remedy is usually to clarify APIs, ownership, dependency direction, and separate models; it does not necessarily require jumping straight to microservices.

## 24. Common mistakes

**Assuming every Bounded Context must be a microservice.** A Bounded Context is a model boundary. It can be deployed inside the same application.

**Treating a monolith as a single Bounded Context.** One process can contain multiple business models and languages. Divide by semantics and responsibilities.

**Organizing packages by shared technical layers.** This can blur business boundaries. Organize by context first, then divide layers inside.

**Sharing Entities to avoid mapping.** Two contexts may have different interpretations and lifecycles. Use contracts, IDs, snapshots, or projections.

**Calling internal classes directly because of the same JVM.** This creates implementation coupling. Use public APIs.

**Letting multiple contexts write to the same table.** Ownership and invariants become fragmented. Only the owner should write master data.

**Using a shared transaction for every workflow.** This can create coupling and large transactions. Use it only when business consistency genuinely requires it.

**Using events for every interaction.** Events increase requirements around deduplication, ordering, and observability. Use synchronous calls when they are simpler and appropriate.

**Splitting into microservices too early.** The organization takes on network failures, deployments, monitoring, and data consistency before there is a need. Start with clear modules if one process is sufficient.

## 25. Process for designing Bounded Contexts in a Monolith

1. **Discover business models:** use domain expert language, workflows, and rules to identify model areas.
2. **Define Bounded Contexts:** describe responsibilities, terminology, Aggregates, and owned data for each context.
3. **Build a Context Map:** determine which context provides facts or services to which context and the corresponding relationship type.
4. **Organize modules by context:** place domain, application, API, and infrastructure inside each module.
5. **Design public APIs:** expose only the necessary commands, queries, results, or events.
6. **Restrict internal access:** use visibility, module boundaries, and architecture tests.
7. **Establish data ownership:** only the owner writes master data; define snapshots and projections on consumers.
8. **Choose interaction styles:** synchronous calls, internal events, or process managers according to use-case requirements.
9. **Define transaction boundaries:** protect invariants at the owner and coordinate shared transactions only with clear business justification.
10. **Test modules and workflows:** unit, contract, integration, architecture, and end-to-end tests.
11. **Deploy as a single unit:** share the pipeline and runtime while keeping module responsibilities clear.
12. **Evaluate service extraction needs:** split only when scaling, releases, security, compliance, or operations create concrete reasons.

## 26. Review checklist

- Does each Bounded Context have its own model and language?
- Does everyone distinguish model boundaries from deployment boundaries?
- Are modules organized by context rather than only by technical layers?
- Do other contexts use only public APIs instead of importing internal classes?
- Are Aggregates and persistence records prevented from being shared across contexts?
- Does every piece of master data have a clear owner?
- Do consumers store snapshots/projections with clear meaning and data freshness?
- Are synchronous and asynchronous interactions chosen based on business needs?
- Do events handle duplicates, errors, and ordering?
- Do shared transactions have clear business justification?
- Are there architecture tests to prevent invalid dependencies?
- Can internal implementations change without forcing consumers to change?
- Are there concrete operational reasons before splitting into microservices?

## 27. Key principles to remember

A Bounded Context defines the boundary of a business model and language; it is not required to be a separate process or deployment unit. A monolithic application can contain multiple contexts if each context maintains a clear model, behavior, data ownership, and public API.

Organize code by Bounded Context, restrict dependencies to public APIs, avoid sharing Aggregates or persistence models, and let each context own its data. A Modular Monolith lets you leverage the simplicity of a single deployment unit while preserving DDD boundaries. When needs for independent scaling, releases, security, or operations emerge, modules with clear contracts and ownership will serve as a solid starting point for extracting services.
