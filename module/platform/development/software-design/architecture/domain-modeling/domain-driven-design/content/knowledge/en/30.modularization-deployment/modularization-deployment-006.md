# Avoiding a Distributed Monolith with Dense Cross-Calling Dependencies

A system having many services does not guarantee a good distributed architecture. If a simple business operation must sequentially call across many services, if services read and write the same database, if a change in one context forces many others to change, or if the entire system must deploy together, that architecture may have become a **distributed monolith** — a monolithic system split across multiple processes.

In Domain-Driven Design (DDD), Bounded Context boundaries identify where a domain model and business language have consistent meaning. Yet splitting code into services named after modules or database tables does not automatically create independent boundaries. A boundary only has value when it preserves ownership of models, data, rules, and deployment decisions within a clear scope.

This lesson explains how to recognize dense cross-calling dependencies, trace their causes in domain and integration design, choose appropriate boundaries, reduce unnecessary synchronous communication, and evolve a system so parts can change independently.

## 1. What is a Distributed Monolith?

A Distributed Monolith is a system deployed as multiple services or processes that remain tightly coupled like a monolithic application.

Services may run on different machines, use separate containers, and expose separate endpoints. Nevertheless, a change or outage in one service easily forces many other services to change, redeploy, or go down with it.

For example, an order confirmation request passes through a chain:

    API Gateway
        |
        v
    Order Service
        |
        v
    Customer Service
        |
        v
    Pricing Service
        |
        v
    Inventory Service
        |
        v
    Shipping Service
        |
        v
    Billing Service

If every step is a synchronous request and each step must wait for the previous one, an Order operation depends on the response time and availability of every service in the chain. If Shipping only needs order information after the order is confirmed, calling Shipping synchronously inside the request can create unnecessary coupling.

Such a system carries the operational overhead of microservices while retaining the coupling and failure blast radius of a monolith.

### Distinguishing concepts

| Architecture style | Key characteristics | Common risks |
|---|---|---|
| Well-modularized Monolith | Single deployment unit, modules with internal boundaries | Modules may gradually cross-depend without enforcement |
| Modular Monolith | Single deployment unit, explicit module ownership and internal APIs | Requires architectural discipline to preserve boundaries |
| Microservices | Multiple deployment units, each owning distinct responsibilities and data | Operational, communication, and consistency overhead |
| Distributed Monolith | Multiple deployment units tightly coupled and forced to change together | Latency, cascading failures, release coupling, hard testing |

A distributed monolith is not a specific technology. It is the result of misplaced boundaries and dependency relationships.

## 2. Signs of dense cross-calling dependencies

Do not conclude a system is a distributed monolith merely because it makes many HTTP calls. Look at coupling across change, data, runtime, and operations.

Notable signs include:

- A single business request routinely calls sequentially across many services.
- A service cannot complete a use case if a group of other services is temporarily unavailable, even when the business does not strictly need them right then.
- Services frequently call back into one another.
- A schema or field change in one service forces multiple consumers to edit code at the same time.
- Multiple services read or write the same database/schema.
- Services share domain entities or libraries containing mutable business rules.
- A service cannot deploy independently because it must wait for other services to release together.
- A minor fault triggers cascading timeouts and retry storms.
- End-to-end tests require booting nearly the entire system to run.
- Teams cannot point to which service owns a specific business decision or piece of data.

### Signs from the release process

If changing one response field in Pricing forces Order, Checkout, Promotion, Invoice, and Reporting to release in the same batch, contracts between contexts may be too tight.

If all services must upgrade versions simultaneously because they share a domain library, internal models are being shared across deployment boundaries.

### Signs from operational incidents

If Customer Service being slow slows down Order, that may make sense when Order needs to validate a Customer decision. Yet if an Order reporting page also hangs just because Customer Service is unavailable, reporting may have a runtime dependency on data it should own as a projection.

Evaluate each dependency by use case and business consequence rather than applying one blanket rule to every call.

## 3. Distinguishing necessary coupling from unnecessary coupling

A business system always has relationships between concepts. You cannot and should not eliminate all dependencies.

For example:

- Order needs price confirmation before finalizing a transaction.
- Inventory must decide whether stock can be reserved.
- Billing needs to know receivables have been established.
- Shipping needs to know the delivery address has been confirmed.

These are real business relationships. The question is which context makes the decision, when the decision must be confirmed, and how other contexts learn the result.

### Necessary coupling

Coupling can be acceptable when:

- A use case needs a current decision from the owning context.
- An invariant must be protected at the authoritative source.
- A command asks another context to perform behavior.
- Two contexts have a clear business relationship and stable contract.
- Latency and dependency availability fit within the use case's SLA.

### Unnecessary coupling

Coupling can usually be reduced when:

- A consumer calls another service just to fetch display fields.
- A request queries multiple contexts sequentially when data could be materialized.
- One context reads another context's tables directly.
- Consumers depend on the provider's internal classes, enums, or persistence schemas.
- Every small change requires synchronized releases.
- An event or snapshot could meet the need, yet the system calls an API row by row.

The goal is not to erase all communication, but to keep only meaningful dependencies and make their commitments explicit.

## 4. Measuring dependency density with a call graph

A useful way to understand coupling is drawing the call graph between services.

- Nodes represent services or bounded contexts.
- Directed edges represent a call or dependency.
- Edges can be labeled synchronous, asynchronous, read, or command.
- Edges can record frequency, latency, timeouts, and criticality.

Example of a call graph with many cross-links:

    Order ------> Customer
      |  \          |
      |   \         v
      v    ------> Pricing
    Inventory <----|
      |  \          |
      v   \         v
    Shipping ----> Billing
       ^              |
       |              v
       +------------ Order

Call cycles and reverse dependency paths make changes and incident handling unpredictable.

### Metrics worth observing

| Metric | Meaning | Design question |
|---|---|---|
| Direct dependencies | How many other services does one service depend on? | Does it hold too many external responsibilities? |
| Fan-out | How many downstream calls does one request trigger? | Can data be batched or materialized? |
| Call depth | How many tiers deep is the call chain? | Can unnecessary synchronous steps be removed? |
| Synchronous critical path | How many calls sit on the response path? | Can part of it move to async? |
| Cross-context cycles | Are there dependency cycles between contexts? | Is ownership or integration direction wrong? |
| Change coupling | How many services does one change affect? | Are contracts stable and independent? |
| Release coupling | How many services must deploy together? | Are implementations shared instead of contracts? |

No single threshold for service count or call depth fits every system. Metrics point out where to investigate; final decisions must rest on use cases, latency budgets, failure semantics, and ownership.

## 5. Where does DDD help identify boundaries?

DDD starts from the business model, not from a target number of services.

A Bounded Context is a boundary within which a consistent model and language are used. The same word can carry different meanings across contexts.

For example:

- In Sales, Customer can represent a prospective buyer and contact details.
- In Billing, Customer can be the party responsible for payment and tax information.
- In Shipping, Recipient can be the person receiving goods at a specific address.

You do not necessarily need one Customer service supplying a single Customer model to everyone.

### Finding boundaries through business responsibilities

Ask:

- Which business decisions is the context accountable for?
- Which invariants does it own?
- Which language does it use to describe concepts?
- For what business reasons does it change?
- Which data does it need from other contexts?
- Can it execute its use cases without accessing another context's internal database?
- Who is responsible for developing and operating it?

A good boundary groups behaviors and data that change together while minimizing coordination with the rest of the system.

### A Bounded Context does not automatically equal one microservice

A bounded context can be deployed:

- As a module inside a modular monolith.
- As a dedicated service.
- As a small group of services if clearly justified.
- As part of a legacy system wrapped with adapters.

Deployment decisions must account for operational capacity, load, security, team ownership, and independent deployment needs.

## 6. Start with a Modular Monolith when boundaries are unstable

If domain models and ownership are not yet clear, a modular monolith is often a suitable starting point.

An application can contain modules:

    application
      sales
      order
      inventory
      billing
      shipping

Each module owns:

- Its own domain model.
- Its own application use cases.
- Its own persistence adapters.
- A clear internal public API.
- Events or integration contracts when exchange is needed.

Modules can run in the same process and share deployment infrastructure, yet they do not arbitrarily access one another's internal packages or tables.

### Benefits

- Internal calls have no network latency.
- Local transactions can be used where appropriate.
- Easier debugging and testing.
- No immediate need to operate many services, brokers, and pipelines.
- Boundaries can shift as domain understanding grows.
- Establishes a foundation for splitting deployments later if genuine needs arise.

### A Modular Monolith is not an arbitrary monolith

If all modules access each other's repositories and entities, having package folders does not achieve modularity.

You must control:

- Dependency direction.
- The module's public API.
- Package visibility.
- Data ownership.
- No importing internal implementations.
- Architecture tests to catch unauthorized dependencies.

## 7. Design module APIs around use cases

Other modules should interact with the owning module through a public API expressing business intent.

For example, Order needs to reserve stock. Instead of accessing InventoryRepository or editing InventoryEntity directly, Order calls a port or application API:

~~~java
public interface InventoryReservation {
    ReservationResult reserve(
            ProductId productId,
            WarehouseId warehouseId,
            Quantity quantity,
            OrderId orderId
    );
}
~~~

The port implementation belongs to the Inventory module. Order only knows the contract needed to complete its use case.

While modules sit in the same process, the call can be a method invocation. If deployment is split later, the contract can be implemented over HTTP or messaging without pushing Inventory's internal models into Order.

### Contracts should be small and stable

Do not expose entire Aggregates or persistence entities in the public API. Provide only:

- Meaningful commands.
- Purpose-built queries.
- Result or error contracts.
- Selected events.
- Necessary identities and versions.

An API like getEverythingForOrder() returning a giant object containing Customer, Product, Inventory, Payment, and Shipping is usually a sign that contexts have not clarified their exchange needs.

## 8. Avoid circular dependencies between modules

Circular dependencies render boundaries meaningless.

Example:

    Order -> Inventory
    Inventory -> Order

If Order needs Inventory to reserve stock and Inventory calls back into Order to ask whether the order is valid, the two modules lock together.

This can be resolved by:

- Having Order send a reserve command to Inventory.
- Having Inventory validate conditions under its ownership.
- Having Inventory emit ReservationAccepted or ReservationRejected.
- Having Order update its state according to the outcome.
- If Order info is needed, sending minimal data in the command or using an agreed contract.

Inventory should not load the Order Aggregate from the Order database. If Inventory needs data to decide, identify the exact data and its authoritative source.

### Dependency inversion

A higher-level module can define a port expressing the use case's need. A concrete adapter implements communication with another module or external system.

This prevents application/domain layers from depending directly on HTTP clients, brokers, or the provider's persistence schema.

However, interfaces do not magically erase coupling. If the contract contains the other module's full object graph, semantic dependency remains.

## 9. Do not use a Shared Database as an integration contract

A strong indicator of a distributed monolith is multiple services reading and writing the same database schema.

Common problems:

- One service renames or alters a column and breaks another service.
- It is unclear which service owns invariants.
- Two services update the same record under different rules.
- Migrations require coordinating multiple releases.
- Business logic is scattered across multiple codebases.
- Per-service tests fail to reflect real behavior under concurrent writes.

Each bounded context should own its data and persistence schema. Other contexts access data via APIs, commands, events, or intentionally created projections.

### A shared database may exist during a transition phase

For legacy systems, separating databases immediately may not be feasible. In that case:

- Identify the owner for each table or data group.
- Allow only the owner to write authoritative data.
- Have consumers use views, read replicas, or controlled adapters.
- Document accesses outside ownership.
- Gradually migrate consumers onto contracts.
- Set a plan to eliminate shared writes.

The key is not letting a shared database remain an unmanaged long-term contract.

## 10. Choose synchronous calls when the use case genuinely needs an immediate answer

Synchronous requests fit when the caller needs the outcome to continue deciding within the same interaction.

Examples:

- Pricing confirms a quote is still valid before an Order is confirmed.
- Inventory decides whether a reservation succeeded.
- Payment provider returns an authorization result while checkout waits.
- Credit Management decides whether a transaction exceeds the credit limit.

In these cases, define:

- Timeouts.
- Error semantics.
- Retry policies.
- Idempotency.
- Latency budgets.
- Behavior when the provider is unavailable.
- Who holds authority for the final decision.

### Keep the synchronous path short

If a request must sequentially call A → B → C → D, total latency can approach the sum of each step's latency, before counting queueing and retries.

A long chain also creates many points that can time out or fail. Identify which steps truly must finish before returning a response and which steps can run post-commit.

## 11. Move side effects and secondary updates to asynchronous integration events

Many actions do not belong on the synchronous response path.

For example, after an Order is confirmed:

- Sending confirmation emails.
- Updating customer activity.
- Pushing data to analytics.
- Creating fulfillment tasks.
- Updating search projections.

Order can commit the Confirmed state and publish OrderConfirmed. Consumers handle their parts independently.

    Order
      |
      | commit + outbox
      v
    OrderConfirmed
      |
      +------> Notification
      |
      +------> Analytics
      |
      +------> Fulfillment
      |
      +------> Customer Activity

This reduces synchronous calls and frees the producer from knowing every consumer.

### Events must express facts that occurred

The event OrderConfirmed means the Order has been confirmed. It should not merely be a disguised command expecting consumers to guess what to do.

If you need a context to perform an action, send a targeted command. If you are announcing a fact that occurred, publish an event.

## 12. Do not replace every API with Events

Asynchronous messaging is not a cure-all for every kind of coupling.

Events can make workflows harder to follow if:

- Consumers have unclear ownership.
- Event payloads lack stable semantics.
- Idempotency or replay is missing.
- There is no way to track the workflow.
- A use case needs an immediate decision, yet the system only emits an event and assumes success.
- Too many tiny events form an obscure distributed workflow.

Choose by semantics:

| Need | Suitable mechanism |
|---|---|
| Ask a context to perform behavior and need an immediate result | Synchronous command/API |
| Announce a fact that has occurred | Integration event |
| Read data frequently with acceptable eventual consistency | Local projection/read model |
| Aggregate queries across multiple contexts | Query composition or projection |
| Long-running, multi-step stateful process | Process Manager/Saga |
| Infrequently changing data | Batch or cache with policy |

## 13. Avoid chatty APIs and N+1 service calls

A chatty API forces the caller to make many small requests to fulfill one use case.

For example, Order calls Product Service for each order line:

    for each orderLine:
        productService.getProduct(productId)

A 40-line order can trigger 40 network calls. With per-call latency, the request becomes slow and error-prone.

Improvements include:

- Batch queries by list of IDs.
- Local projections for display data.
- APIs with response shapes tailored to the use case.
- Caches with TTLs and invalidation policies.
- Fetching only required fields.
- Separating data requiring synchronous verification from display-only data.

Avoid building giant composite APIs that expose the entire internal model. Batch endpoints still need small, focused contracts.

## 14. Local Read Models reduce runtime dependencies

A context may need data from another context for searching or display. Rather than calling an API on every request, the consumer can maintain a local projection.

For example, Sales needs to search customers by name and membership tier. Customer Management emits CustomerProfileChanged. Sales updates CustomerSearchProjection with the needed fields.

The projection does not become the authoritative source. If Sales wants to lock an account, it must still send a command to Customer Management.

### Accept eventual consistency intentionally

Define:

- How much lag is acceptable for the projection?
- How will overly stale data be presented?
- Which use cases may use stale data?
- Which use cases must verify against the source?
- How are consumer lag or lost events detected?

A search screen can tolerate a few minutes of lag. Credit decisions or stock reservations usually need confirmation at the owning context.

## 15. Data and invariants must belong to one clear owner

If multiple services write the same business fact, there is no single place protecting invariants.

For example, if both Order and Inventory track stock quantities and update them independently, concurrent orders can cause copies to diverge.

Inventory should own:

- On-hand quantity.
- Reserved quantity.
- Reservation lifecycle.
- Rules preventing reserving beyond available quantity.

Order owns:

- The order.
- Order lines.
- Business status of the order.
- The decision to confirm an order based on reservation results.

The two contexts communicate with commands and events. Inventory does not need to share its internal Aggregate with Order.

### Practical rules

- One business fact has one authoritative source.
- Other contexts may keep references or projections.
- Consumers do not modify the owner's authoritative data.
- Invariants are protected in the owning context.
- Historical snapshots are stored where transactions must be reconstructed.

## 16. Use Context Maps to clarify relationships between contexts

A Context Map describes how Bounded Contexts integrate and influence one another.

Common relationships:

| Relationship | Meaning | What to watch for |
|---|---|---|
| Customer/Supplier | One context supplies data or capabilities to another | Contracts and change prioritization |
| Conformist | Consumer adopts the provider's model | Semantic coupling must be recognized |
| Anti-Corruption Layer | Consumer translates external models into internal models | Prevents external language from leaking into domain |
| Open Host Service | Provider publishes a clear protocol/contract | Stable contract for many consumers |
| Published Language | Shared interchange language published and governed | Versioning and compatibility |
| Partnership | Two teams coordinate closely toward a shared goal | Requires deliberate change coordination |
| Shared Kernel | A subset of a model agreed to be shared by two contexts | Small scope and strict change governance |

Do not choose relationships based purely on technology. A Context Map must reflect ownership, change authority, and real dependency levels.

### Anti-Corruption Layer reduces semantic coupling

If a provider returns legacy status codes, the consumer should not import that enum directly into its domain model. An adapter can translate it into internal concepts.

    Legacy API
        |
        v
    ACL / Translator
        |
        v
    Local Domain Language

An ACL lets you swap external providers or schemas without rewriting every domain behavior.

## 17. Manage contracts so services can evolve independently

A good contract does not expose the provider's implementation details.

Specify:

- Required and optional fields.
- Identity and version.
- Timestamp semantics.
- Error codes.
- Idempotency keys for write commands.
- Schema version.
- Rules for unknown enums/values.
- Backward compatibility.
- Deprecation policy.

Avoid changing a field's meaning without changing versions or notifying consumers. Adding optional fields is usually more compatible than changing types or removing fields currently in use.

### Do not share domain classes as contracts

Sharing a Java library containing Order, Customer, Money, or JPA entities across services means an internal change can force multiple services to bump versions together.

You can share schema contracts, generated clients, or serializers at a technical level, yet consumers should still map into their own internal models.

## 18. Transactions and Sagas when a use case spans multiple contexts

A business transaction may require multiple contexts to participate. For example, checkout:

1. Pricing validates the quote.
2. Inventory reserves stock.
3. Payment authorizes.
4. Order confirms.
5. Fulfillment begins processing.

Do not assume a single database transaction spans all services. Each context typically commits its own local transaction.

A Saga or Process Manager orchestrates progress:

    CheckoutRequested
          |
          v
    Validate Quote
          |
          v
    Reserve Inventory
          |
          v
    Authorize Payment
          |
          v
    Confirm Order
          |
          v
    Checkout Completed

If Payment authorization fails after Inventory has reserved stock, the workflow can send ReleaseReservation. This is business-meaningful compensation.

### Distinguish intermediate states from completion

An Order can sit in PendingConfirmation while awaiting reservation and payment. Do not display Confirmed before mandatory conditions are satisfied.

A workflow needs:

- Correlation ID.
- Per-step state.
- Timeouts and deadlines.
- Bounded retries.
- Idempotency.
- Compensation.
- Manual review for unrecoverable cases.

## 19. Choosing Orchestration or Choreography

Two common coordination styles:

- **Orchestration:** a Process Manager coordinates the next step and tracks state.
- **Choreography:** each context reacts to events and emits subsequent events.

| Criterion | Orchestration | Choreography |
|---|---|---|
| Business flow | Centralized in the workflow | Distributed across events |
| State tracking | Easy to see in Process Manager | Requires strong correlation and observability |
| Coupling | Consumers know workflow commands/steps | Consumers depend on event semantics |
| Best suited for | Long workflows with branches and compensation | Independent reactions with few steps |
| Risk | Orchestrator becomes overly central | Hidden flows, hard debugging, event loops |

Do not create a giant orchestrator that knows every domain detail. It should only manage progress and step transition conditions. Business decisions remain in the owning contexts.

Choreography also has limits. If you must read many events to understand one use case, modeling the workflow explicitly with a Process Manager may be clearer.

## 20. Handle failures to avoid cascading failure

A synchronous dependency can propagate errors to the caller if left unbounded.

Commonly needed mechanisms:

- Short timeouts matched to the latency budget.
- Bounded retries only for transient failures.
- Exponential backoff with jitter.
- Circuit breakers.
- Bulkheads to isolate resources.
- Rate limits.
- Business-policy fallbacks.
- Idempotency for commands with side effects.

Never retry indefinitely. Retries can add load when a provider is already overloaded and trigger retry storms.

### Timeouts must fit the entire request budget

If an API has a 2-second deadline, each sequential downstream call cannot have a 2-second timeout. Split the latency budget across steps and propagate deadlines/cancellation where infrastructure supports it.

### Circuit breakers do not replace boundary design

Circuit breakers limit damage when a provider fails. They do not make an unnecessary dependency valid. If a screen only needs a projection, it is better not to call the provider on that request at all.

## 21. Observability for cross-service dependencies

When a request spans multiple services, you must be able to trace the entire journey.

You should have:

- Distributed traces with trace IDs across services.
- Correlation IDs for workflows.
- Structured logs with service, operation, and outcome.
- Per-dependency latency metrics.
- Error rates and timeout rates.
- Consumer lag and event age.
- Saga duration and stuck workflow counts.
- Dashboards for critical dependencies.

A trace might show Order took 1.8 seconds, with Pricing taking 100 ms, Customer taking 1.2 seconds, and Inventory taking 300 ms. That data reveals the actual critical path.

Avoid logging sensitive payloads or complete customer data. Traces need enough metadata for investigation without leaking data.

## 22. Testing to detect a distributed monolith

Architecture testing should verify module boundaries and integration contracts.

Useful test types:

| Test | What to verify |
|---|---|
| Architecture test | Modules do not import internal packages of other modules |
| Module contract test | Public API only exposes defined commands/queries/results |
| Consumer contract test | Consumers are compatible with provider events/APIs |
| Integration test | Transactions and outbox/inbox behave properly |
| Failure test | Provider timeout does not break use cases that do not need it |
| Resilience test | Retries/circuit breakers do not cause duplicate side effects |
| Workflow test | Saga handles success, timeout, rejection, and compensation |
| Deployment test | Service can build/deploy independently against contracts |

An important test simulates an unavailable provider. If a feature that only displays a projection fails because a source service is offline, the runtime dependency may be unnecessary.

### Testing release independence

Try changing an internal implementation without altering the contract. If consumers must edit code or release simultaneously, coupling may be leaking through the contract.

Not every service must deploy at any time with zero coordination. Yet coordination should stem from real business or contract changes, not arbitrary sharing of classes and databases.

## 23. Refactoring away from a distributed monolith

Do not split or merge large numbers of services all at once. Identify the highest-impact dependency and address it use case by use case.

A possible roadmap:

1. **Map dependencies:** record call graphs, shared databases, shared libraries, and release dependencies.
2. **Establish ownership:** identify which context owns each business fact and invariant.
3. **Pick the most painful use case:** high latency, cascading failures, or release coupling.
4. **Classify dependencies:** synchronous decision, read-only lookup, event notification, or workflow.
5. **Design contracts:** minimal, versioned commands/queries/events.
6. **Build local projections:** for read-heavy data that tolerates eventual consistency.
7. **Transfer write authority:** only the owner updates authoritative data.
8. **Eliminate shared models/database writes:** move consumers onto adapters/contracts.
9. **Reduce call depth:** move side effects to events or workflows.
10. **Add resilience and observability:** timeouts, idempotency, tracing, lag, and reconciliation.
11. **Test independently:** contracts, failures, and deployments.
12. **Re-evaluate boundaries:** based on real changes and operations.

### Strangler pattern

For legacy systems, capabilities can be replaced incrementally:

    Existing Monolith
       |        |
       |        +----> Legacy capability
       |
       +----> New bounded context
                  |
                  v
             New data owner

A gateway or adapter routes selected use cases to the new capability. Gradually shift data ownership and traffic, then retire the old path.

Do not let two systems write authoritative data for long periods. If temporary dual-writes are unavoidable, define a reconciliation strategy, an end date, and a clear owner.

## 24. When should a module be extracted into a service?

A module does not need to become a service just because it has its own package or database.

Consider splitting deployment when concrete needs exist:

- Independent scaling due to markedly different load profiles.
- Security or compliance isolation.
- Dedicated ownership and operational team.
- Independent deployment schedule.
- Separate availability requirements.
- Ability to keep contracts and data ownership stable.
- Distributed operational costs offset by concrete benefits.

Do not split simply because:

- A module has many classes.
- One team wants to use a different framework.
- You want one service per domain object.
- Microservice count is treated as a maturity metric.
- You want to avoid internal refactoring.
- A service has messy code whose business boundaries remain undefined.

Splitting deployment increases costs in networking, observability, security, deployment, data consistency, and incident response. Sufficiently strong justification is required.

## 25. Example redesign of an order confirmation flow

### Design with dense cross-calls

    Checkout API
       |
       v
    Order Service
       |
       +--> Customer Service (get profile)
       |
       +--> Pricing Service (get price per line)
       |
       +--> Inventory Service (get available per line)
       |
       +--> Shipping Service (get options)
       |
       +--> Billing Service (create invoice)
       |
       v
    Return success

Problems:

- Repeated per-line calls.
- Too many services on the critical path.
- Shipping and Billing may only need notification after the order is confirmed.
- Display data and decision data are mixed together.
- No clear intermediate states.
- One downstream error can fail the entire request.

### Design aligned with ownership and workflows

    Checkout
       |
       v
    Order Application
       |
       +--> Pricing: validate quote
       |
       +--> Inventory: reserve stock
       |
       +--> Payment: authorize
       |
       v
    Order: confirm and commit
       |
       +--> OrderConfirmed event
                 |
                 +--> Fulfillment
                 +--> Billing
                 +--> Notification
                 +--> Analytics

Customer profile and product display data can be read from projections if the use case allows. Quotes and reservations are decisions requiring confirmation in their owning contexts. Billing and Notification can run post-commit if permitted by the business.

If Payment authorization succeeds but Order commit fails, the workflow must handle the authorization per policy, such as voiding the authorization. If Inventory reservation succeeds but Payment is declined, the workflow sends release reservation.

The result is a shorter synchronous path, and post-commit steps can proceed independently. Because this remains a distributed workflow, it still requires idempotency, correlation, timeouts, and status tracking.

## 26. Checklist for avoiding a Distributed Monolith

Before creating or extracting a service, verify:

- Are Bounded Context boundaries based on language and business responsibilities?
- Does each business fact have a clear owner?
- Are invariants protected in the authoritative context?
- Does the service have a small, stable public API?
- Are there circular dependencies between contexts?
- Does a single request call sequentially across too many services?
- Can read-only data use projections or batch queries?
- Are critical decisions confirmed at the owning source?
- Are there shared database writes or shared domain models?
- Do contracts have versioning and compatibility policies?
- Do commands and events have clear semantics?
- Are event consumers idempotent with replay/reconciliation?
- Do long workflows have an appropriate Process Manager/Saga?
- Are timeouts, retries, circuit breakers, and bulkheads designed per use case?
- Are distributed tracing and correlation IDs in place?
- Can a service build and deploy independently when contracts do not change?
- Do tests simulate provider timeouts and partial failures?
- Is there a concrete operational reason for each deployment boundary?
- Is there a roadmap to eliminate shared writes or temporary dual-writes?

## 27. Conclusion

A distributed monolith emerges when a system is divided into many services yet remains tightly coupled in call graphs, data, contracts, and releases. Multiple deployment units do not automatically create independence. If a small change or outage in one context forces many others to halt with it, current boundaries need examination.

DDD helps locate boundaries through Bounded Contexts, business language, ownership, and invariants. A Modular Monolith can be the right step while boundaries stabilize. When deployment must be split, each service must own clear decisions and data, communicate via small contracts, and use synchronous calls for decisions needing immediate results while using events/projections for read needs or side effects that can be processed afterward.

Measure call graphs, latency, failures, and change coupling; reduce chatty APIs and shared writes; use Sagas for cross-context workflows; and add idempotency, resilience, and observability. Evolving use case by use case based on operational evidence helps the system achieve genuine boundary independence without adding distribution purely for show.
