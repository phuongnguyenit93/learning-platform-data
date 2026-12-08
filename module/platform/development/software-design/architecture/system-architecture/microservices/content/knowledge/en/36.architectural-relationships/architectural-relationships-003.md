# Microservices with DDD in Designing Business Boundaries

> **Topic:** Software Design Architecture → System Architecture → Microservices → Architectural Relationships.  
> **Goal:** use Domain-Driven Design (DDD) to identify microservice boundaries based on business needs; distinguish subdomains, bounded contexts, aggregates, and service boundaries; design ubiquitous language, context maps, integration contracts, and data ownership; recognize flawed service decompositions that turn a system into a distributed monolith.

## 1. The Problem: Splitting Services by Database Tables Does Not Create Business Boundaries

An e-commerce platform has tables for `Customer`, `Order`, `OrderItem`, `Payment`, `Inventory`, `Shipment`, and `Product`. The development team splits each table group into a service:

- Customer Service owns the `Customer` table.
- Order Service owns `Order` and `OrderItem`.
- Payment Service owns `Payment`.
- Inventory Service owns `Inventory`.
- Shipping Service owns `Shipment`.
- Product Service owns `Product`.

The initial diagram looks reasonable, but business questions quickly expose problems:

- Order Service needs to read and update Customer addresses directly to confirm orders.
- Payment Service imports `OrderEntity` to inspect status.
- Inventory Service must join a transaction with Order to reserve stock.
- Shipping Service directly updates `Order.status` when creating a shipment.
- A minor change to the Customer schema forces multiple services to release together.
- Services share an `OrderStatus` enum, yet each interprets statuses differently.

The system has multiple processes and deployments, yet business ownership remains shared. A change in one domain ripples across other teams; cross-database transactions and shared models erode independent deployability.

**Domain-Driven Design (DDD)** provides a way to define boundaries around business models and language. The goal is to find areas where a single team can consistently own rules, data, and change lifecycles.

DDD is not a mechanical formula that turns every bounded context into a microservice. It helps you understand the domain first before deciding how to deploy.

## 2. What Is DDD?

**Domain-Driven Design** is a software development approach centered on the business domain. Engineers and domain experts collaborate to build models reflecting how the business operates, using a shared language and refining models as understanding evolves.

DDD is typically presented in two parts:

- **Strategic design:** understanding the domain, partitioning subdomains, identifying bounded contexts, context relationships, and ownership.
- **Tactical design:** building entities, value objects, aggregates, repositories, domain services, domain events, and application services within a context.

In microservices design, strategic design is especially critical because it identifies service boundaries. Tactical patterns help enforce invariants within those boundaries.

Do not begin by choosing a framework, container count, or database count. Start by asking: **which business areas have their own models, rules, and language?**

## 3. Domain, Subdomain, and Bounded Context

These three concepts are related but not synonymous.

| Concept | Meaning | E-Commerce Example |
| --- | --- | --- |
| **Domain** | The entire business area served by the system | Online retail |
| **Subdomain** | A sub-problem with distinct goals and rules | Catalog, Order, Payment, Inventory |
| **Bounded Context** | A boundary within which a model and ubiquitous language have consistent meaning | Fulfillment context uses its own shipment model |
| **Microservice** | A software deployment and operational unit | Shipping Service |
| **Aggregate** | A cluster of objects managed as a single consistency unit in the domain model | Shipment aggregate |

A subdomain belongs to business analysis. A bounded context is a boundary of model and language. A microservice is a deployment choice. They often align closely, though a one-to-one mapping is not mandatory.

A bounded context can be deployed inside a modular monolith first and extracted into a service when independence is needed. Conversely, a single microservice may occasionally serve multiple very small contexts if they share ownership and lifecycles—evaluate carefully before merging.

## 4. Subdomain Classification

DDD commonly distinguishes:

### 4.1. Core Domain

Capabilities that create competitive advantage and directly impact business strategy.

Examples:

- Proprietary pricing or promotion algorithms.
- Inventory allocation rules across a warehouse network.
- Differentiated purchasing and fulfillment experiences.

The core domain warrants strong modeling investment and deep team expertise. Do not bury differentiating rules inside a generic shared library.

### 4.2. Supporting Subdomain

Capabilities needed by the business that are not primary differentiators.

Examples:

- Policy-based return request management.
- Notification orchestration.
- Internal catalog administration workflows.

Can be built in-house or use suitable off-the-shelf products depending on specificity and cost.

### 4.3. Generic Subdomain

Common capabilities where standard or purchased solutions often work well.

Examples:

- Identity authentication.
- Standard email/SMS delivery.
- Basic file storage.
- Standard scheduling or auditing functions.

This classification guides investment priorities. It is not a ranking of operational criticality; a generic subdomain can still be vital for availability or security.

## 5. Bounded Context: A Boundary of Model and Language

A bounded context defines where a domain model carries consistent meaning. The same term can mean different things across contexts:

| Term | Sales Context | Warehouse Context | Finance Context |
| --- | --- | --- | --- |
| Product | Item a customer selects to buy | SKU and storage unit | Line item on accounting documents |
| Order | Sales commitment | Picking request | Basis for revenue recognition |
| Customer | Buyer and shopping experience | Consignee | Payer / receivables party |
| Available | Sellable under policy | Allocatable stock | Quantity recognized per period |

Forcing every context to share a single `Product` class causes some contexts to carry meaningless fields or depend on another context's logic.

**A bounded context is more than a package namespace.** It requires defined ownership, models, rules, language, and integration boundaries.

## 6. Ubiquitous Language: One Shared Language per Context

**Ubiquitous Language** is the language shared by domain experts and developers within a bounded context, reflected consistently across discussions, documentation, code, and tests.

Example in the Order Context:

- `PlaceOrder`
- `ConfirmOrder`
- `CancelOrder`
- `OrderLine`
- `OrderTotal`
- `OrderConfirmed`

In the Payment Context:

- `AuthorizePayment`
- `CapturePayment`
- `RefundPayment`
- `PaymentAttempt`
- `Settlement`
- `Chargeback`

Every context does not need to use the same terms or classes. What matters is that **each context has a clear language**, while cross-context communication uses contracts that explain meanings and mappings.

A sign of a weak model is developers constantly asking "what does this status mean?" or sharing an enum whose values are interpreted differently by consumers.

### 6.1. Language in Code

Class, method, event, and test names should reflect the business:

~~~java
public final class Order {
    public void confirm(ConfirmationPolicy policy) {
        if (!policy.canConfirm(this)) {
            throw new OrderCannotBeConfirmedException(id);
        }
        this.status = OrderStatus.CONFIRMED;
    }
}
~~~

This is an illustrative example. In a real model, the policy may reside in the aggregate or a domain service depending on the rules. The key point is that methods express business behavior rather than exposing setters that let external code mutate state arbitrarily.

## 7. Discovering Boundaries via Capabilities and Business Workflows

A practical way to discover contexts is to analyze business capabilities and workflows.

Example purchasing workflow:

~~~mermaid
flowchart LR
  B[Browse catalog] --> C[Place order]
  C --> I[Reserve inventory]
  I --> P[Authorize payment]
  P --> O[Confirm order]
  O --> S[Create shipment]
  S --> D[Deliver]
~~~

The diagram shows a business sequence, not necessarily a single distributed transaction. Each step has an owner and can communicate via commands/events.

Ask:

- Who decides whether an order qualifies for confirmation?
- Who owns stock quantities and reservations?
- Who decides whether a payment is captured/refunded?
- Who owns shipments and delivery statuses?
- Which rules change together?
- Which teams must coordinate to change a feature?
- Which data must be immediately consistent?
- Which data can be updated asynchronously?

Good boundaries typically enclose a group of rules that change together and can enforce internal invariants.

## 8. Do Not Split Services by Nouns or Tables

Common problematic decompositions:

- One service per table.
- One service per entity.
- One service per CRUD endpoint.
- One service per team without considering workflows.
- One service per tiny bounded context that lacks standalone meaning.
- Dumping everything into a Common Service because teams share a class.

For example, splitting `OrderHeader Service` and `OrderItem Service` rarely produces two independent capabilities. Adding or removing a line item often requires checking totals, discounts, shipping, and order status; the two services must coordinate constantly.

Conversely, Payment typically has its own security, ledger, idempotency, external provider integrations, and lifecycle. It has clear business justification for its own boundary.

**A table is not a service boundary.** Look at who owns invariants and who has authority to change data.

## 9. Context Map: Describing Relationships Between Bounded Contexts

A context map illustrates how bounded contexts depend on and collaborate with one another.

Common DDD relationships include:

- **Partnership:** two teams depend on each other and coordinate closely, co-evolving their models.
- **Shared Kernel:** a small model slice jointly owned by multiple contexts.
- **Customer–Supplier:** upstream provides a model/contract; downstream consumes it.
- **Conformist:** downstream adopts the upstream model with little influence over it.
- **Anti-Corruption Layer (ACL):** downstream translates external models into its internal model.
- **Open Host Service:** upstream provides a stable protocol/interface for many consumers.
- **Published Language:** a public schema/contract used for communication.
- **Separate Ways:** two contexts require no direct integration.

These relationship names describe organizational and semantic ties; they do not mandate specific technologies.

### 9.1. Context Map Example

~~~mermaid
flowchart LR
  C[Catalog Context] -->|Published API| S[Sales Context]
  S -->|OrderPlaced event| I[Inventory Context]
  S -->|Payment request| P[Payment Context]
  P -->|Payment result| S
  I -->|Reservation result| S
  S -->|OrderConfirmed event| F[Fulfillment Context]
  EXT[External tax provider] -->|ACL| S
~~~

Sales may be upstream for some events while downstream of Catalog. Relationships do not have to be strictly unidirectional across the whole system; document them per contract.

## 10. Customer–Supplier and Open Host Service

In a Customer–Supplier relationship, the upstream team provides an API/schema that the downstream team needs. Downstream can communicate contract requirements, while upstream retains ownership of the model and release schedule.

**Open Host Service** is a stable interface designed by upstream for multiple consumers, instead of forcing each consumer to access its database or internal classes.

For example, Catalog provides:

- `GET` product summary.
- `GET` price display data by currency/region.
- `ProductUpdated` events following schema versions.

Order does not access Catalog tables directly. If it needs snapshot data at purchase time, Order stores the required fields on the order line according to business contracts.

This reduces runtime and build coupling to Catalog's internal storage.

## 11. Anti-Corruption Layer: Protecting Downstream Models

When integrating with legacy systems or external providers using different models, an ACL translates data and behavior:

~~~text
Legacy ERP API
      |
      v
ACL adapter
      |
      v
Order domain model
~~~

For example, the ERP uses statuses `A`, `B`, `X`; Order uses `CREATED`, `CONFIRMED`, `CANCELLED`. The ACL handles mapping and unknown statuses.

An ACL helps:

- Prevent legacy models from leaking into new domains.
- Isolate provider protocols/auth/serialization.
- Swap providers with minimal domain impact.
- Write tests for mappings and errors.
- Protect semantics when upstream changes fields.

An ACL should not turn into a layer holding all downstream business logic. Rules belonging to Order should stay in Order.

## 12. Shared Kernel: Use Only for Genuine Shared Ownership

A Shared Kernel is a small piece of model/code jointly managed by two contexts. For instance, two contexts might share a stable `PostalCode` value object if its semantics are truly identical.

Requirements:

- Small, explicitly listed scope.
- Joint ownership/decision process.
- Compatibility tests for all consumers.
- Release and deprecation schedules.
- Keep system-wide entities/repositories out of the kernel.

If two teams lack coordination mechanisms, a Shared Kernel easily turns into a common library locking every team to the same version.

Not every identically named type has identical semantics. A `CustomerId` in Sales may not equal an `AccountId` in Finance.

## 13. Aggregate: Consistency Boundary Within a Context

An **Aggregate** is a cluster of entities/value objects managed as a single consistency unit. An aggregate has a root that enforces invariants and coordinates internal changes.

Example Order aggregate:

~~~text
Order (Aggregate Root)
  - orderId
  - customerReference
  - status
  - lineItems[]
  - shippingAddressSnapshot
  - total
~~~

The Order root can enforce:

- No adding line items once the order is cancelled.
- Each line quantity must be valid.
- Totals are computed according to policy.
- Only valid state transitions are permitted.

Routing operations through the aggregate root prevents callers from mutating child entities arbitrarily and breaking invariants.

### 13.1. An Aggregate Is Not a Database Table

An aggregate may span multiple tables; one table may store fields of an aggregate. Boundaries are determined by consistency requirements and domain behavior, not ORM mappings.

### 13.2. Small Aggregates and Short Transactions

Oversized aggregates cause lock contention across unrelated updates. Undersized aggregates make cross-aggregate invariants hard to protect.

A commonly useful guideline: **one transaction updates one aggregate**; when changes must span multiple aggregates/services, consider domain events, sagas, or eventual consistency workflows instead of spanning transactions across databases.

This is a guideline, not an absolute law. Base decisions on invariants and persistence capabilities.

## 14. Entity and Value Object

An **Entity** has identity and a lifecycle. Two entities with identical attributes but different IDs are distinct objects.

A **Value Object** is defined by its values, is typically immutable, and has no separate identity.

Example:

~~~java
public record Money(
    long amountMinor,
    String currency
) {
    public Money {
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("currency is required");
        }
        if (amountMinor < 0) {
            throw new IllegalArgumentException("amount cannot be negative");
        }
    }
}
~~~

This is a simplified example; a real domain must handle refunds/negative amounts, currency scales, overflow, and business rounding rules.

An Order is an entity; `Money`, `AddressSnapshot`, or `Quantity` can be value objects. Do not turn every object into a JPA entity just to persist it.

## 15. Domain Service and Application Service

Two service types that are often confused:

- **Domain Service:** holds business rules that do not naturally belong to a single entity or aggregate.
- **Application Service:** orchestrates use cases, transactions, authorization context, repositories, and external ports.

Example:

~~~java
public final class PlaceOrderHandler {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentPort payments;

    public PlaceOrderHandler(
            OrderRepository orders,
            InventoryPort inventory,
            PaymentPort payments
    ) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
    }

    public OrderResult handle(PlaceOrderCommand command) {
        // Orchestrate the use case; production requires explicit transaction,
        // idempotency, retry, and workflow policies.
        return OrderResult.pending(command.orderId());
    }
}
~~~

This is a skeleton, not a complete implementation. The application service orchestrates; aggregates/domain services guard internal rules. Do not push all logic into controllers or application services and call it DDD.

## 16. Repositories Belong to Aggregates/Domains

A repository provides an abstraction for the domain/application to work with aggregate persistence:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

The implementation may use JPA, JDBC, or a document database. The domain does not need to import Hibernate annotations or Payment entities.

A repository should generally focus on an aggregate root; avoid creating generic repositories for every table merely to expose CRUD endpoints.

For read-heavy queries, use separate query models/projections rather than forcing every query through aggregate repositories. Command models and read models can differ when contracts are clear.

## 17. Domain Events: Announcing What Happened

A domain event represents a meaningful occurrence within the domain, typically in the past tense:

- `OrderPlaced`
- `OrderConfirmed`
- `PaymentCaptured`
- `StockReserved`
- `ShipmentDispatched`

Example:

~~~java
public record OrderPlaced(
    String eventId,
    String orderId,
    String customerId,
    long occurredAtEpochMillis
) {}
~~~

A domain event is usually raised by an aggregate or use case. When publishing outside the context, define an integration event contract. The two concepts are related but do not have to be identical; an integration event can be a designed schema so consumers do not depend on internal models.

### 17.1. Domain Events vs. Integration Events

- **Domain event:** describes a change within the internal domain model.
- **Integration event:** a public message sent to other bounded contexts.

Integration events require versioning, ownership, schema compatibility, event IDs, timestamps/sequences, and appropriate duplicate/ordering rules.

Do not publish an entire aggregate object as an event. That leaks internal models and tightly couples consumers.

## 18. Context Boundaries and Microservice Boundaries

A bounded context can be deployed as a service when it has:

- Clear team ownership.
- Its own model and language.
- Sufficiently independent change lifecycle.
- Data ownership.
- Stable API/event contracts.
- Operational reasons for independent deployment, scaling, or isolation.

Multiple bounded contexts can remain in a modular monolith when:

- Independent scaling/deployment is not yet needed.
- The team is still small.
- Business operations require local consistency.
- Distributed operational costs outweigh service-splitting benefits.

**DDD does not require many microservices.** A modular monolith with clean module boundaries is often an effective intermediate step that can be split later.

## 19. Does One Bounded Context Always Equal One Microservice?

Not necessarily.

### 1:1

One context deployed as one service. This is an intuitive mapping when ownership and lifecycles are clear.

### 1:N

A large context may be deployed across multiple processes/services for scaling, isolation, or team ownership while preserving a consistent model and authority. For example, read/query components may separate from the write model.

### N:1

A single deployment may host multiple small contexts in a modular monolith or one service when their lifecycles and ownership align closely. Maintain module boundaries to avoid sprawling shared database logic.

Do not use service count as a measure of maturity. Measure changeability, reliability, ownership, and coupling.

## 20. Data Ownership: Services Own Their Data

A service should be the authority for the domain data it owns. Consumers access it through APIs, events, or intentionally provided read models.

Examples:

- Order owns order state and purchase-time snapshots.
- Payment owns payment attempts, capture/refund statuses, and ledger references.
- Inventory owns stock/reservations/movements.
- Shipping owns shipments/tracking.

Do not let Order directly update the Payment table or let Shipping modify Order rows. Send commands/requests or emit events and let the owner enforce invariants.

### 20.1. Database-per-Service Does Not Require a Separate Server

Each service can use a separate database/schema/collection on shared managed infrastructure, provided permissions and ownership are cleanly separated. What matters is that other services do not depend on internal schemas or write directly to the owner's data.

If a shared DB server causes contention or a shared failure domain, that is an operational trade-off to evaluate separately.

## 21. Cross-Context Workflows: Avoid System-Wide Transactions

Placing an order may involve Order, Inventory, and Payment. A single ACID transaction across three services/databases typically introduces coupling and operational fragility.

Use a **Saga** instead:

~~~mermaid
flowchart LR
  O[Create pending order] --> I[Reserve inventory]
  I --> P[Authorize payment]
  P --> C[Confirm order]
  P -. failure .-> RI[Release inventory]
  I -. failure .-> CO[Cancel pending order]
  C --> E[Emit OrderConfirmed]
~~~

If Payment fails, the workflow releases inventory and cancels the pending order. This is **compensation**, not a physical rollback of a global transaction.

Define timeouts, retries, idempotency, state machines, compensation failures, and manual recovery. A saga may outlive the initial HTTP request.

## 22. Orchestration and Choreography

**Orchestration:** a coordinator directs the steps and stores workflow state.

Pros: clear flow visibility, centralized timeout/compensation logic. Cons: the coordinator can accumulate too much domain logic or become a bottleneck.

**Choreography:** services react to events and emit follow-up events.

Pros: no central coordinator; each context reacts to its events. Cons: distributed flow is harder to see globally and can produce complex event chains.

Choose by workflow:

- Many steps, explicit compensation, and state tracking needed: orchestration may fit.
- Simple reactions to domain events: choreography may fit.
- Avoid letting one event trigger a 15-service chain that is hard to debug without workflow visibility.

Either way, each context still owns its own state and invariants.

## 23. Integration Patterns Between Bounded Contexts

| Pattern | When to Use | Considerations |
| --- | --- | --- |
| Synchronous API | Immediate result or on-demand query needed | Timeouts, availability, runtime coupling |
| Command | Requesting an owner to perform an action | Idempotency and outcome |
| Domain/integration event | Asynchronous change notifications | Duplicates, ordering, schema evolution |
| Published Language | Multiple consumers need a stable contract | Versioning and governance |
| ACL | Upstream/legacy model differs from internal domain | Mapping and ownership |
| Shared Kernel | Small model slice genuinely co-owned | Coordination and release coupling |
| Read model/projection | Consumer needs aggregated queries | Eventual consistency and freshness |
| Separate Ways | No direct integration needed | Accept separate data |

Do not pick event-driven just to reduce HTTP calls. If the client needs to know immediately whether stock was reserved, a synchronous request may fit; if the workflow is long-running, an asynchronous process may be better.

## 24. Designing Contracts from the Domain, Not the ORM

A public API should express use cases:

~~~http
POST /orders/ORD-100/confirmation
Content-Type: application/json

{
  "confirmationReason": "PAYMENT_AUTHORIZED"
}
~~~

Response:

~~~json
{
  "orderId": "ORD-100",
  "status": "CONFIRMED",
  "version": 7
}
~~~

Contracts should not accept all internal fields of `OrderEntity` and copy them straight into the database. The owner must decide which fields can change and which transitions are valid.

A good contract:

- Uses terms of the bounded context.
- Defines validation/error semantics.
- Supports idempotency for appropriate commands.
- Specifies concurrency/version strategies if needed.
- Maintains backward compatibility.
- Hides persistence details.

## 25. Model Boundaries and Versioning

A public contract can evolve additively:

- Add optional fields.
- Add new endpoints.
- Add new event types with clear consumer fallbacks.
- Deprecate old fields before removing them.
- Evolve enums safely.

Breaking changes need versioning/migration strategies. However, API versioning cannot fix broken model boundaries. If consumers must know the provider's entire internal entity, the two services remain tightly coupled even with `/v2`.

Some client parsers fail on unknown enum values; test tolerant vs. strict parsing policies. Event consumers should handle unknown events intentionally rather than silently dropping important events.

## 26. Team Ownership and Conway's Law

Architecture often mirrors an organization's communication structure. If three teams edit the same database/model, service boundaries probably do not reflect real ownership.

DDD prompts the questions:

- Who is the domain expert?
- Who owns the business rules?
- Who is on call when data is wrong?
- Who approves contract changes?
- Who owns migrations and incidents?
- Who decides deprecation?

A good service boundary should have one team able to make decisions and own it end-to-end. A shared platform team can exist, but the platform should provide shared capabilities rather than owning domain rules.

## 27. Context Maps and Organizing Change

Context maps should be maintained as living documentation:

- Context name and owner.
- Key models/terms.
- Upstream/downstream relationships.
- API/event contracts.
- Data ownership.
- Consistency expectations.
- Team and escalation paths.
- Known coupling and migration plans.

When a service needs to change a contract, the map identifies impacted consumers and compatibility timelines. You do not need giant diagrams of every class; focus on critical boundaries and dependencies.

An outdated context map can be as dangerous as having none: a team believes it owns data while a batch job still writes directly to it.

## 28. Discovering Bounded Contexts in a Workshop

A practical workshop sequence:

1. Pick a business capability or workflow.
2. Invite domain experts, operators, and developers.
3. List commands, events, policies, rules, and states.
4. Name items using ubiquitous language.
5. Mark places where a term changes meaning.
6. Identify invariants requiring immediate consistency.
7. Identify data/logic owners.
8. Draw a context map and integration points.
9. Note open uncertainties.
10. Test boundaries against a real business change: which teams must edit, and which deployments must coordinate?
11. Decide between modular monolith and service deployment.
12. Finalize ownership and measure coupling after rollout.

Event Storming is a useful workshop technique: participants lay out domain events on a timeline, then identify commands, policies, aggregates, external systems, and bounded contexts. It is a discovery tool and will not produce the right architecture without domain expertise.

## 29. Event Storming: Ordering Example

An event flow segment:

~~~text
ProductViewed
AddToCartRequested
CartItemAdded
CheckoutStarted
OrderPlaced
InventoryReservationRequested
InventoryReserved
PaymentAuthorizationRequested
PaymentAuthorized
OrderConfirmed
ShipmentRequested
ShipmentCreated
~~~

Questions:

- Which commands can be rejected?
- Which events are emitted only upon transaction commit?
- Who emits and owns each event?
- Are there automated policies reacting to events?
- Which events are integration contracts?
- Which steps require compensation?
- Which aggregates protect invariants?
- Which states can be eventually consistent?

When a workshop uncovers an event with two interpretations, revisit language and ownership. Do not simply rename a topic while ignoring semantic disagreements.

## 30. Example Design: Order Context

The Order Context may own:

- Order aggregate.
- OrderLine value/entity model.
- Order state machine.
- Pricing snapshot at order placement per policy.
- Shipping address snapshot needed for the order.
- Order repository.
- Place/confirm/cancel use cases.
- `OrderPlaced`/`OrderConfirmed` integration events.

Order does not necessarily own:

- Current customer profile.
- Internal payment ledger.
- Physical inventory stock.
- Carrier tracking internals.

Order can store references and snapshots needed to preserve transaction history. Storing snapshots is a domain decision: price and address at order time may need to stay immutable for the order even if Customer or Product changes later.

## 31. Example Design: Payment Context

The Payment Context may own:

- Payment aggregate/attempt.
- Authorization, capture, refund, and chargeback lifecycles.
- Provider adapters.
- Idempotency keys and transaction references.
- Payment ledger/auditing.
- `PaymentAuthorized`/`PaymentCaptured`/`PaymentFailed` events.

Payment does not need to import `OrderEntity`. It accepts commands with an order reference, amount, currency, and idempotency key per contract. Payment validates its own constraints; Order owns the order-state workflow.

A `PaymentCaptured` event may cause Order to update its state, but Order does not directly modify payment records.

## 32. Example Design: Inventory Context

The Inventory Context owns:

- SKU/warehouse stock.
- Reservation aggregate or allocation model.
- Stock movements.
- Reservation expiry/release.
- Available-to-promise policy.
- `InventoryReserved`/`ReservationRejected` events.

Order sends reservation requests per contract. Inventory verifies availability and enforces invariants. Never allow Order to decrement stock directly via SQL.

Some systems partition inventory by warehouse/SKU to scale; aggregate and consistency boundaries must weigh oversell tolerance, reservations, and fulfillment.

## 33. Separating Read Models from Domain Models

UI queries often need data from multiple contexts. Do not force multiple domains into a single aggregate just because a screen wants one JSON payload.

Create a projection instead:

~~~text
Catalog events ----\
Order events --------> Product/Customer dashboard projection
Payment events -----/
Shipping events ----/
~~~

A projection can be owned by a read/query context and be eventually consistent. It is not the source of truth for business writes.

Define freshness, replay, schema versioning, data lineage, and access controls. If a projection lags, the UI should display appropriate freshness status.

## 34. Signs of Wrong Boundaries

- A simple use case requires modifying 5 services and 4 databases.
- Two services write to the same table or jointly enforce the same invariant.
- Shared domain models keep growing.
- Consumers directly read provider databases.
- Every deployment requires multiple teams to release together.
- A service acts purely as a CRUD proxy without clear ownership.
- Services are so tiny that every request fans out across many services just to finish one internal operation.
- One oversized service holds multiple unrelated languages and policies.
- API contracts mirror JPA entities.
- Events carry entire internal objects.
- Domain rules live in gateways or shared utilities.
- Teams do not know who owns bad data.
- Integration tests always require booting the entire system.
- A minor field change triggers coordinated releases across the platform.

No single symptom is conclusive on its own; examine frequency, blast radius, and actual business changes.

## 35. Distributed Monoliths from Misapplied DDD

A distributed monolith often exhibits:

- Multiple services/repositories/containers.
- A shared database or shared domain library.
- Sequential synchronous calls for every use case.
- Coordinated releases.
- Unclear shared transaction semantics.
- A central group dictating every model.
- Failures cascading across service chains.

Splitting deployments without separating ownership and models only makes a distributed system harder to operate.

Mitigation:

1. Define boundaries by capability/invariants.
2. Revoke direct access to owner data.
3. Place explicit contracts on APIs/events.
4. Reduce synchronous dependencies.
5. Choose consistency per use case.
6. Establish team ownership and release lifecycles.
7. Keep module boundaries if separate deployment isn't needed yet.

## 36. Modular Monolith Is a Valid Step

Bounded contexts can be implemented inside a single codebase/process while preserving module boundaries:

~~~text
application
  customer-context
  catalog-context
  order-context
  payment-context
  inventory-context
  shipping-context
  shared-kernel (only if genuinely needed)
~~~

Rules:

- Modules do not access other modules' internal packages.
- Communication goes through explicit internal interfaces/events.
- Persistence ownership belongs to each module.
- Do not import internal entities across contexts.
- Test architecture rules.
- Extract deployments later once operational needs are understood.

A modular monolith reduces network and operational complexity while the domain is still stabilizing, though it requires module discipline to avoid sliding back into a big ball of mud.

## 37. Measuring Boundary Quality via Real Changes

Good boundaries ensure:

- Features in one context usually change within one team.
- Schema migrations have an owner.
- Contract changes have an inventory of consumers.
- Deploying one service does not force unrelated releases.
- Dependency failures have proper timeouts/fallbacks.
- Data invariants are protected inside the owner.
- Cross-context synchronous calls are controlled.

Track:

- Number of services changed per business feature.
- Count of coordinated deployments.
- Count of direct database dependencies.
- Count of shared entity/model packages.
- Contract breaking changes.
- Cross-service transaction/workflow failures.
- Lead time from merge to production.
- MTTR when a dependency degrades.

Do not optimize by forcing service or call counts to an arbitrary target; understand the trade-offs.

## 38. Migrating from Legacy Boundaries to DDD Boundaries

A practical roadmap:

1. **Discover:** map workflows, domain language, tables, teams, and dependencies.
2. **Model:** propose subdomains/bounded contexts and invariants.
3. **Validate:** test against real use cases and domain experts.
4. **Modularize:** establish module boundaries inside the monolith where appropriate.
5. **Expose contracts:** replace direct DB access with APIs/events.
6. **Backfill/CDC:** migrate data to new owners.
7. **Strangler:** route capabilities to new services.
8. **Observe:** measure behavior, latency, data mismatches, and team coordination.
9. **Cut ownership:** establish a single write owner.
10. **Retire coupling:** remove shared entities, direct DB access, and legacy compatibility code.

You do not need to split every domain at once. Pick capabilities with clear boundaries, clear value, and manageable migration risk.

## 39. Checklist for Evaluating a Bounded Context

### Domain Model

- [ ] Ubiquitous language understood by domain experts.
- [ ] Terms and states carry consistent meaning.
- [ ] Subdomain classification exists.
- [ ] Invariants and business rules are defined.
- [ ] Aggregate boundaries protect consistency.
- [ ] Entities/value objects have clear identity/semantics.

### Ownership

- [ ] A single owner team is accountable.
- [ ] Data and schema have clear authority.
- [ ] Other services do not write directly to internal storage.
- [ ] Domain rules are not buried in shared utilities/gateways.
- [ ] Change and support policies exist.

### Integration

- [ ] Context map and upstream/downstream ties are clear.
- [ ] API/event contracts are versioned.
- [ ] ACLs are used when external models differ from internal ones.
- [ ] Shared Kernel is small and governed.
- [ ] Timeouts/retries/idempotency are appropriate.
- [ ] Eventual consistency and read freshness are documented.

### Deployment

- [ ] Operational justification exists for the deployment boundary.
- [ ] Can release independently when required.
- [ ] Observability and runbooks are in place.
- [ ] Failure domains and scaling needs are defined.
- [ ] If not yet split, module boundaries in the monolith remain protected.

## 40. Self-Check Questions

**1. How do a domain and a subdomain differ?**  
A domain is the overall business area; a subdomain is a portion of the problem with distinct goals/rules within that domain.

**2. Is a bounded context synonymous with a microservice?**  
No. A bounded context is a model/language boundary; a microservice is a deployment choice. A context can live inside a modular monolith.

**3. Why can one word have different models across contexts?**  
Because Sales, Warehouse, and Finance care about different attributes/rules; forcing one shared model creates coupling and meaningless fields.

**4. Where is Ubiquitous Language used?**  
In domain discussions, documentation, code, tests, and event/API terms within the same context.

**5. How do core, supporting, and generic subdomains help?**  
They guide where to invest in modeling, where to build in-house, and where standard solutions can be used.

**6. What does a context map show?**  
Bounded contexts, upstream/downstream directions, and collaborative/integration relationships among them.

**7. What problem does an Anti-Corruption Layer solve?**  
Translating external models/protocols to protect the internal domain from incompatible semantics.

**8. Should a Shared Kernel contain all common entities?**  
No. It should only contain a small model slice genuinely co-owned by contexts under clear governance.

**9. What does an aggregate root protect?**  
Aggregate invariants, ensuring valid state transitions go through a single entry point.

**10. Why is a single transaction spanning three microservices dangerous?**  
It introduces tight coupling and complex failure handling; sagas/compensation are typically used for cross-service workflows instead.

**11. Are domain events and integration events the same?**  
Not necessarily. Integration events are public contracts designed for consumption by other contexts.

**12. When is a modular monolith appropriate?**  
When domains/teams/deployments do not yet require operational separation, while clear module ownership is still needed.

**13. What are the signs of a distributed monolith?**  
Multiple services where small changes require coordinated releases, shared DB access, and tightly coupled synchronous calls.

**14. Should you create a separate service for every table?**  
No; boundaries should follow capabilities and invariants rather than storage structures.

**15. How do you know boundaries are well-designed?**  
Test with a real business change: owners, data, models, and releases can evolve within a contained scope without dragging in unrelated contexts.

## 41. References

- Eric Evans — Domain-Driven Design: https://www.domainlanguage.com/ddd/
- Vaughn Vernon — Implementing Domain-Driven Design: https://vaughnvernon.com/
- Martin Fowler — Bounded Context: https://martinfowler.com/bliki/BoundedContext.html
- Martin Fowler — Context Mapping: https://martinfowler.com/bliki/ContextMapping.html
- Martin Fowler — Microservices: https://martinfowler.com/articles/microservices.html
- Microsoft — Domain analysis for microservices: https://learn.microsoft.com/en-us/azure/architecture/microservices/model/domain-analysis
- Microsoft — Identify microservice domain model boundaries: https://learn.microsoft.com/en-us/azure/architecture/microservices/model/microservice-boundaries
- Microsoft — Tactical DDD: https://learn.microsoft.com/en-us/azure/architecture/microservices/model/tactical-domain-driven-design
- Microsoft — DDD-oriented microservice: https://learn.microsoft.com/en-us/dotnet/architecture/microservices/microservice-ddd-cqrs-patterns/
- EventStorming: https://www.eventstorming.com/
- Domain-Driven Design Community: https://dddcommunity.org/

**Takeaway:** DDD helps discover microservice boundaries through **business language, capabilities, invariants, and ownership**. Bounded contexts define models; aggregates protect internal consistency; context maps clarify relationships; APIs/events and ACLs guard boundaries. Only split into separate deployments when the benefits of ownership, change velocity, scaling, or isolation outweigh distributed system operational costs.
