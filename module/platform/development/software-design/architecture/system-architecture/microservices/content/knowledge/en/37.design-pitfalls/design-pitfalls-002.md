# Splitting Services by Database Table or Technical Layer

A system is not considered microservices simply because it has many processes, repositories, or APIs. The value of this architecture comes from capability boundaries that can change, deploy, and operate relatively independently. A common mistake is splitting an application by **data structure**—turning each database table into a service—or by **technical layer**—one service only handles controllers, one only handles business logic, and one only handles database access. The result may be a large number of small services, yet a simple business change still crosses multiple teams, multiple network calls, and multiple deployments.

For example, an order creation feature may need to write an Order, update Inventory, create a Payment, and emit a Notification. If the architecture is split into Table Service, Repository Service, Business Service, and Controller Service, the components do not reflect business ownership. A change to order status may force multiple services to change together; transactions become fragmented; when an error occurs, each team only sees one slice of the journey. When each table is a service, boundaries are even worse: `OrderService` may have to call `CustomerTableService`, `OrderItemTableService`, `AddressTableService`, and `PaymentTableService` just to complete a single operation.

This lesson explains why **splitting by database table** and **splitting by technical layer** typically produce a distributed monolith, how to identify appropriate boundaries by bounded context and business capability, and how to transition step by step without downtime or loss of data consistency.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish decomposition by table, technical layer, technical function, and business capability.
- Recognize the signs of a multi-service system that still behaves with monolithic coupling.
- Explain why a database table, entity, controller, repository, or utility class is not automatically a service boundary.
- Identify bounded contexts, aggregates, business capabilities, and data ownership.
- Evaluate transaction boundaries, consistency, latency, failure isolation, and release independence when splitting services.
- Design API/event contracts based on business behavior rather than exposing table CRUD.
- Decide when to keep modules in a modular monolith, when to extract a service, and when to consolidate overly granular services.
- Plan refactoring with strangler/expand-contract approaches while preserving data control and rollback capability.
- Measure coupling and coordination cost before and after architectural changes.
- Avoid anti-patterns such as shared database writes, chatty APIs, generic CRUD services, and layer services.

## 2. What Should a Service Boundary Reflect?

A service should be organized around a **meaningful business capability**, together with the data and rules it is responsible for. Consumers should invoke a contract expressing business intent—such as `CreateOrder`, `ReserveInventory`, `CapturePayment`, or `CalculateQuote`—rather than fragmented technical operations like `InsertOrderRow`, `UpdateAddressTable`, and `SaveOrderItem`.

A useful service boundary typically has these traits:

- A business team or owner understands and is accountable for its behavior.
- Data and invariants have clear ownership.
- Public contracts are stable enough for consumers.
- Most internal changes do not force consumers to deploy simultaneously.
- SLOs, dashboards, runbooks, and on-call ownership can be defined.
- Failure behavior and recovery paths are clearly specified.
- Its scope is large enough that the benefits of independence outweigh network, deployment, and operational costs.

A service does not have to own exactly one table, one entity, or one endpoint. A bounded context can contain multiple tables, multiple aggregates, and multiple APIs. Conversely, a table may be read by multiple systems via APIs or read models, while write authority and semantic definition should belong to a single owner.

## 3. Three Commonly Confused Decomposition Styles

| Decomposition style | How it splits | Example | Common issues |
|---|---|---|---|
| By database table | Each table or group of tables becomes a service | `CustomerTableService`, `OrderTableService` | Distributed CRUD, cross-service transactions, schema coupling |
| By technical layer | Each application tier becomes a separate service | `ControllerService`, `BusinessService`, `RepositoryService` | Every request traverses many hops, components change together |
| By business capability | Each service owns a capability/bounded context | Order, Payment, Inventory | Requires clear domain boundaries and contracts |
| By specialized technical function | A subsystem with distinct operational needs | Search indexing, media processing | Can make sense if owner, contract, and failure behavior are clear |

Not every service named after a technical function is wrong. Search indexing, image processing, identity infrastructure, or notification delivery can be sensible subsystems if they have distinct workloads, lifecycles, and contracts. The problem is **choosing boundaries solely because of code or database structure**, without considering behavior and ownership.

## 4. Anti-Pattern 1: One Microservice per Database Table

Suppose the initial database has these tables:

~~~text
customers
addresses
orders
order_items
payments
payment_transactions
inventory
products
shipments
~~~

A mechanical split might create:

~~~text
CustomerTableService
AddressTableService
OrderTableService
OrderItemTableService
PaymentTableService
PaymentTransactionTableService
InventoryTableService
ProductTableService
ShipmentTableService
~~~

When a user places an order, `OrderTableService` must call `OrderItemTableService` to save each line, `AddressTableService` to verify the address, `CustomerTableService` to fetch customer details, `PaymentTableService` to create a payment, and `InventoryTableService` to reserve stock. These services do not represent independent behaviors; they merely wrap CRUD operations on individual tables.

### 4.1. Why does this split cause problems?

**A business operation turns into a chain of network calls.** An internal SQL transaction becomes multiple network requests. Every hop adds latency, timeouts, retries, and distinct failure modes.

**ACID transactions are fractured.** Previously, `Order` and `OrderItem` could be written in a single database transaction. After splitting, `Order` is created while the `OrderItem` call times out, leaving behind an incomplete order.

**The schema becomes an unintended API.** Consumers must understand table structures, column names, relationships, and update rules. Internal schema changes force multiple services to change.

**Business rules get scattered.** The rule "an order must have at least one valid item" may live in `OrderTableService`, `OrderItemTableService`, or both. No single place owns the invariant.

**Ownership becomes unclear.** Who is responsible when an order has a header but lacks items? The owner of the `orders` table or `order_items`? Users do not care which table failed; they need a complete order.

### 4.2. A CRUD service is not a domain service

A CRUD service typically exposes:

~~~text
POST   /orders
GET    /orders/{id}
PUT    /orders/{id}
DELETE /orders/{id}
~~~

If the API merely forwards database operations and exposes every field, it is usually a remote persistence layer. A domain service may offer read/write operations, but its API should express business intent and protect invariants:

~~~text
POST /orders
POST /orders/{id}/confirm
POST /orders/{id}/cancel
GET  /orders/{id}/summary
~~~

For instance, `ConfirmOrder` can verify order state, inventory reservation, payment authorization, and business conditions. Consumers cannot directly update a status column to bypass the state machine.

## 5. Better Design: Order Service Owns the Order Aggregate

An Order Service can own multiple related tables:

~~~text
Order Service
  - orders
  - order_items
  - order_addresses_snapshot
  - order_status_history
  - order_outbox
~~~

These tables serve a single bounded context and are updated according to Order invariants. The service exposes APIs/events with business semantics:

~~~text
CreateOrder(command)
ConfirmOrder(orderId)
CancelOrder(orderId, reason)
GetOrder(orderId)
OrderCreated(event)
OrderConfirmed(event)
OrderCancelled(event)
~~~

Other services do not access internal tables directly. Payment owns payment attempts/ledgers; Inventory owns reservations/stock; Catalog owns product information. Order can store snapshots of required attributes at order placement time—such as product name, accepted price, or shipping address—according to the domain's data rules.

### 5.1. A service can contain multiple aggregates

Do not turn every aggregate or every table into a separate service. If aggregates need to change together in one transaction, share an owner, and share a lifecycle, they can reside in the same service/bounded context. Split only when justified by ownership, consistency, scaling, security, or independent rate of change.

## 6. Anti-Pattern 2: Splitting Services by Technical Layer

A traditional layered application typically has:

~~~text
Presentation / Controller
        |
Business / Service
        |
Repository / Data Access
        |
Database
~~~

These layers are a reasonable way to organize code **inside one application**. But turning each layer into an independent microservice:

~~~text
Browser
   |
Controller Service
   |
Business Logic Service
   |
Repository Service
   |
Database Service
~~~

forces a simple request through multiple processes just to execute a single flow. This is a remote procedure chain built from internal structure, not capability boundaries.

### 6.1. Consequences of layer services

- **Increased network hops:** every call incurs latency, connection management, and serialization.
- **Failure propagation:** a `Repository Service` outage breaks all business operations above it.
- **Deployment coupling:** changing a method signature in `Business Service` can force `Controller Service` and `Repository Service` to upgrade together.
- **Blurred ownership:** Controller Team, Business Team, and Repository Team all share responsibility for a single behavior.
- **Distributed debugging:** traces must span multiple services even though the logic belongs to one capability.
- **Misaligned scaling:** one layer can scale independently without resolving bottlenecks in another layer.
- **Expanded security surface:** each remote layer introduces extra endpoints, identities, authorization checks, and network policies.
- **Complex testing:** unit/integration tests must boot or mock multiple processes that provide no independent business value.

### 6.2. Keep layering inside the service

A service can still use a layered or hexagonal architecture internally:

~~~text
Order Service
  API / Controller
        |
  Application Use Cases
        |
  Domain Model
        |
  Ports / Interfaces
        |
  Adapters
    - PostgreSQL repository
    - Kafka publisher
    - Payment client
~~~

Layers communicate via interfaces or function calls within the same deployable unit. They can be tested independently without splitting into network services. When an adapter develops genuine independent operational needs, extracting it can be considered once the contract is clear.

## 7. A Modular Monolith Is Not a Failed Architecture

When domain boundaries are not yet stable, a modular monolith can be a solid choice:

~~~text
Commerce Application
  +-- Catalog Module
  +-- Order Module
  +-- Payment Module
  +-- Inventory Module
  +-- Notification Module
       |
  Shared runtime / one deployment
       |
  Database with schema/ownership boundaries
~~~

Each module has internal APIs, dependency rules, and logical data ownership. Modules must not access another module's internal implementation directly. Package/module boundaries, architecture tests, and module builds can enforce this.

Benefits:

- Internal function calls are fast and easy to debug.
- Transactions can be simpler when business invariants genuinely require them.
- Lower deployment and on-call overhead.
- Teams learn domain boundaries before distributing the runtime.
- Modules can be extracted into services later once contracts and independence needs are well understood.

A messy modular monolith still has the coupling of a traditional monolith. Value comes from enforced module boundaries, not merely from package naming.

## 8. Bounded Context Is a Better Basis for Service Boundaries

A bounded context is the scope within which a domain model and ubiquitous language have consistent meaning.

E-commerce example:

| Context | Model and responsibilities |
|---|---|
| Catalog | Product information, attributes, categories, and publication status |
| Pricing/Promotion | Quotes, prices, policy-based taxes/fees, and promotions |
| Cart | Buyer's temporary selections |
| Order | Order lifecycle, item snapshots, and order status |
| Payment | Payment attempts, authorization, capture, refunds, and ledger |
| Inventory | Stock levels, allocation, and reservations |
| Shipping | Shipments, carriers, and tracking |
| Notification | Email/SMS/push delivery according to consent and templates |

Names can vary by business. A context may contain multiple services if there is a clear need to split, but do not create a service boundary just because an entity has a different name.

### 8.1. The same term can differ across contexts

"Customer" in Order may be a buyer and address snapshot at order placement time. "Customer" in Identity is a login principal. "Customer" in Billing is an invoicing and accounts-receivable entity. Forcing everyone onto a shared `CustomerEntity` can impose an unsuitable schema and lifecycle.

Use APIs/events or read models to share needed data; each context keeps an internal model tailored to its purpose.

## 9. Aggregates and Transaction Boundaries

An aggregate is a business consistency boundary within a domain model. It helps identify which changes must be protected together.

For example, the Order aggregate may contain `Order` and `OrderItems`. Invariants:

- An order must have at least one item.
- Item quantities must be positive.
- Total amount must match line items based on price snapshots.
- Only valid states can transition to `CONFIRMED`.
- A `SHIPPED` order cannot be cancelled through the standard cancellation flow.

These invariants can be verified within a single Order database transaction. There is no need to create separate `OrderHeaderService` and `OrderItemService` just because there are two tables.

Conversely, Payment and Inventory can be separate bounded contexts with their own databases and transactions. When a workflow requires coordination across them, use a saga/process manager, outbox/inbox, idempotency, and contract-defined compensation rather than pretending to have a distributed ACID transaction.

## 10. Data Boundaries: Who Owns the Truth?

A key principle is that **a service owns the authoritative data of its bounded context**. Consumers can read via APIs or subscribe to events to build read models, but they do not write directly to the owner's internal tables.

Example:

~~~text
Order Service
  owns orders, order_items, order lifecycle

Payment Service
  owns payment_attempts, ledger, refunds

Inventory Service
  owns stock and reservations

Catalog Service
  owns product catalog and publication state
~~~

If Order needs to display payment status, it can store a projection/read model fed by `PaymentStatusChanged` events. This projection serves reads and does not make Order the owner of the Payment ledger.

### 10.1. Physical databases and logical ownership

Multiple services can share a single physical PostgreSQL cluster while separating schemas, roles, and access permissions by owner. Sharing database infrastructure is not inherently wrong; **writing across schemas or sharing update privileges on business tables** is what creates dangerous coupling.

Model:

~~~text
PostgreSQL cluster (platform operated)
  +-- order_schema      -> Order Team owns logical schema
  +-- payment_schema    -> Payment Team owns logical schema
  +-- inventory_schema  -> Inventory Team owns logical schema
~~~

Platform/DBA can own backups, patching, replication, and capacity. Domain teams own semantics, schema migrations, query behavior, and business invariants.

## 11. Behavior-Oriented APIs Instead of Exposing Database CRUD

A good API reflects a use case:

~~~http
POST /orders
Content-Type: application/json

{
  "customerId": "C-100",
  "items": [
    { "productId": "P-10", "quantity": 2 }
  ],
  "quoteId": "Q-88"
}
~~~

Order Service can validate the command, store necessary snapshots, and create the order and outbox event in one transaction. Consumers do not need to know how many tables an order spans.

APIs to avoid:

~~~http
POST /tables/orders
PATCH /tables/order_items/123
GET /database/customer/100
~~~

Endpoint naming alone does not determine architecture; what matters is that contracts do not couple consumers to internal persistence schemas or allow bypassing domain invariants.

### 11.1. Commands and queries can differ

- Commands express intent to change state: `ConfirmOrder`, `CancelOrder`.
- Queries express data to read: `GetOrderSummary`, `SearchOrders`.
- Events express facts that have occurred: `OrderConfirmed`.

Not every system needs full CQRS. Yet distinguishing intent makes APIs clearer and reduces consumers manipulating tables directly.

## 12. Anti-Pattern 3: One Service per HTTP Endpoint or Function

Splitting services too finely also creates overhead:

~~~text
GetOrderIdService
CalculateTaxService
FormatAddressService
ValidateQuantityService
ConvertCurrencyService
~~~

A small function can live as a module, class, or internal library. Extract it into a service only when there is a strong operational or ownership rationale: a distinct workload, security boundary, independent lifecycle, reuse behind a stable contract, or isolation need.

One endpoint does not equal one microservice. A single service can expose multiple endpoints for the same capability.

## 13. Chatty APIs and Network Call Chains

If one request must call 12 services in sequence, latency and failure probability climb. Example:

~~~text
GET /order-summary
  -> CustomerTableService
  -> AddressTableService
  -> OrderTableService
  -> OrderItemTableService
  -> ProductTableService
  -> PricingTableService
  -> PaymentTableService
  -> ShipmentTableService
~~~

This is a sign that the consumer is joining tables over the network. An Order Summary API within the Order context can return the required snapshots and statuses; other live information can come from a read model or an intentional query composition layer.

### 13.1. When does API composition make sense?

A BFF or query composition service can call multiple domain APIs to serve a specific screen. This makes sense if:

- It has a clear owner and SLO.
- It only aggregates data for read needs.
- It does not mutate business state across domains.
- It has timeout/degraded behavior and a cache/freshness contract.
- It does not become a home for decision logic belonging to domain owners.

Do not turn a BFF into an intermediary CRUD layer over all tables.

## 14. Release Coupling: The Distributed Monolith

A system can have 15 services yet require deploying them all together on every change. Signs:

- Shared DTO/Entity changes force all consumers to rebuild.
- Consumers demand new fields immediately; producers cannot publish ahead of time.
- All services share a database schema and migrations.
- A common library alters behavior across all services.
- Internal endpoints lack versioning/compatibility contracts.
- Integration tests can only run when the entire system boots together.
- Rolling back one service breaks another.

This is a distributed monolith: multiple processes with a single giant release boundary. Independence requires stable contracts, additive changes, versioning, consumer compatibility tests, data ownership, and separable deployments.

## 15. Transaction and Consistency Coupling

In a monolith, a single transaction can update Order, Payment, and Inventory in the same database. Once split into services, simple cross-database ACID transactions are no longer possible without distributed transactions, which carry operational and availability trade-offs.

Instead of splitting by table, decide **which invariants belong inside one context** and **which workflows can use eventual consistency**.

Checkout example:

~~~text
Checkout workflow
   |
   +--> Order: create PENDING
   |
   +--> Inventory: reserve
   |
   +--> Payment: authorize/capture
   |
   +--> Order: confirm
~~~

If Payment fails, reservations must be released or kept pending according to policy. If the provider times out after capturing, reconciliation is needed. These actions require business owners and state machines; splitting each table into a CRUD service cannot solve them.

### 15.1. Sagas and compensation

A saga breaks a workflow into local transactions with compensating actions if a later step fails. Example:

- Create order.
- Reserve inventory.
- Authorize payment.
- Confirm order.
- If authorization fails, release inventory and mark the order unable to proceed.

Compensation is not a perfect physical rollback. Refunding after capture is a separate business operation that can be asynchronous and incur fees. Saga design must specify intermediate states, retries, timeouts, idempotency, and manual review.

## 16. Evaluating Service Boundaries with Change Scenarios

Instead of asking "can this table be a service?", ask:

- When this rule changes, which teams must be involved?
- Which data must this change share a transaction with?
- Who has authority to decide correctness?
- Does the consumer need raw data or a business decision?
- If the dependency is unavailable, what is the desired behavior?
- Can the service deploy a new version while old consumers are still running?
- Can the data be moved or owned independently?
- Can contracts be tested automatically?
- Is there an owner capable of on-call in production?
- Is the network/observability cost justified by the benefits?

A good boundary groups things that typically change together and separates things with independent reasons to change.

## 17. Comparative Example: Order Design

### Table-based design

~~~text
OrderController
  -> OrderHeaderService
  -> OrderItemService
  -> CustomerService
  -> AddressService
  -> PaymentTableService
  -> InventoryTableService
~~~

Each service exposes CRUD and its database. Creating an order requires many calls, and no single owner is responsible for the entire Order invariant.

### Layer-based design

~~~text
OrderControllerService
  -> OrderBusinessService
  -> OrderRepositoryService
  -> DatabaseService
~~~

Each layer is a separate process. Changing Order logic ripples across APIs and deploys of multiple layers; technical layers have no independent business value.

### Domain-based design

~~~text
Order Service
  - API / application use cases
  - Order domain model
  - Order repository
  - Order schema
  - Outbox
  - SLO / runbook / owner

Payment Service
Inventory Service
Catalog/Pricing Services
~~~

Order keeps internal changes consistent; it interacts with Payment/Inventory via business contracts. Technical layers still exist inside the service.

## 18. Aligning Services with Teams and Ownership

Service boundaries must fit the organization. If every table has a team, one feature may cross 5 teams. If every layer has a team, Controller Team cannot finish a feature until Business Team edits and Repository Team deploys.

Organize by capability:

- Order Team owns order lifecycle, schema, APIs/events, SLOs, and on-call.
- Payment Team owns payment lifecycle, ledger, and provider integration.
- Inventory Team owns stock/reservations.
- Platform Team provides databases/brokers/runtime/observability as self-service capabilities.

One team can own multiple services within the same context; a 1:1 mapping between service and team is unnecessary. The goal is to minimize mandatory coordination for routine changes and clarify accountability during incidents.

## 19. When Does Splitting by Technical Function Make Sense?

Some technical subsystems can be independent services:

- An identity provider serving multiple products with its own security lifecycle.
- Centralized search/indexing with distinct workloads and data pipelines.
- Media processing requiring GPU/worker scaling separate from the main application.
- Notification delivery integrating multiple providers with dedicated retry policies.
- API gateway/edge routing with its own failure domain and operational ownership.
- A developer platform providing provisioning, deployment, and observability.

What makes them valid is being a **complete technical capability with users, contracts, owners, and SLOs**, not matching a box in an MVC diagram.

For instance, an Authentication Service can be a platform capability; however, the rule "a user is eligible for a refund within 30 days" still belongs to the Refund/Payment domain. Separate authentication machinery from business decisions.

## 20. When Might a Single Table Warrant Its Own Service?

A single table is rarely enough reason on its own, but it can indicate an independent capability if:

- It represents an aggregate/domain with its own lifecycle.
- It has an independent owner and policies.
- It has its own API/event contracts.
- It has distinct scaling or security needs.
- It has dedicated data and invariants.
- Consumers genuinely need a capability, not just CRUD.
- It can be operated and recovered independently.

For example, inventory stock may live inside Inventory Service because inventory involves complex reservation, allocation, reconciliation, and concurrency rules. The reason is not that an `inventory` table exists; the reason is **an inventory management capability with its own model and behavior**.

## 21. Anti-Pattern 4: Database Schema Becomes a Public Contract

If consumers read another service's tables directly, internal details become an API:

- Column names and nullability.
- Join structure and foreign keys.
- Enum/status values.
- Index and partition strategies.
- JSON storage formats.
- Transaction commit timing.
- Migration sequences.

Consumers can come to rely on unpublished details, preventing the owner from making internal changes. Ways to reduce coupling:

1. Allow only the owner to write to the schema.
2. Publish APIs/events/read models with clear semantics.
3. Prevent consumers from relying on internal tables.
4. Use snapshots or projections with freshness contracts for data sharing.
5. Perform migrations using expand-contract and compatibility windows.
6. Maintain a catalog recording schema and contract owners.

## 22. Anti-Pattern 5: Building a System-Wide Generic Data Service

A Data Service exposing endpoints like:

~~~text
GET /data/{table}/{id}
POST /data/{table}
PATCH /data/{table}/{id}
DELETE /data/{table}/{id}
~~~

may appear to reduce the number of services, but it usually creates a giant database facade:

- Bypasses domain validation.
- Makes authorization hard to bind to specific business actions.
- Couples all services to a shared schema.
- Turns the data service into a bottleneck with a huge blast radius.
- Strips business owners of control over their data.
- Causes the API to shift whenever database structure changes.

A data platform for analytics, governance, or query federation can make sense, provided it has its own purpose and access policy. Do not use it as a shared write path for business transactions.

## 23. Anti-Pattern 6: Services Split by CRUD Operation

For example, making `CreateOrderService`, `UpdateOrderService`, and `DeleteOrderService` three deployable services. These operations mutate the same order lifecycle and share invariants; splitting them creates unnecessary coupling.

Keep these use cases in Order Service or the Order module. Split only when a capability truly has an independent owner, data, and lifecycle—not because each method can be placed in its own class.

## 24. Anti-Pattern 7: Shared Libraries Containing Every Team's Domain Model

A `common.jar` containing `OrderEntity`, `PaymentEntity`, `CustomerEntity`, `InventoryEntity`, and business rules easily creates compile-time coupling. Every domain change requires releasing a new library version and upgrading consumers. Separate into:

- Stable technical primitives: tracing context, serialization utilities, error envelopes.
- Domain contracts: separately versioned event schemas/API DTOs.
- Domain models: kept inside the owner service.
- Mapping/anti-corruption layers: kept inside consumers to translate models.

Not every DTO needs to be a shared Java class. OpenAPI/AsyncAPI/Avro/Protobuf schemas can serve as contract artifacts; consumers generate clients/models at appropriate versions.

## 25. Refactoring from Table Services to Domain Services

Suppose the system currently has `CustomerTableService`, `OrderTableService`, and `OrderItemTableService`. Transition step by step:

**Step 1 — Inventory behaviors.** List related APIs, consumers, tables, transactions, business rules, and incidents. Identify operations that are always called together.

**Step 2 — Define bounded contexts.** Group tables and rules serving a single capability. For example, `orders`, `order_items`, and `order_status_history` belong to the Order context.

**Step 3 — Assign an owner.** Give one team responsibility for APIs, schemas, migrations, SLOs, runbooks, and releases.

**Step 4 — Design business contracts.** Replace CRUD endpoints with commands/queries carrying clear semantics. Specify errors, idempotency, versioning, and data ownership.

**Step 5 — Build the new service/module alongside.** Read legacy data behind an adapter, implement the new logic, and test compatibility.

**Step 6 — Shift traffic gradually.** Use routing, feature flags, or cohorts. Reconcile results and metrics. Avoid uncontrolled dual writes.

**Step 7 — Transfer write authority.** Establish a single authoritative source. Migrate consumers to the new APIs/events. Progressively block direct writes to legacy tables.

**Step 8 — Reconcile data.** Compare record counts, totals, status transitions, foreign keys, and business invariants.

**Step 9 — Remove old adapters.** Only after zero consumers remain, backup/recovery is verified, and the rollback window has closed.

## 26. Refactoring from Layer Services to a Domain Deployable

Suppose `ControllerService`, `BusinessService`, and `RepositoryService` always release together.

One transition approach:

1. Identify internal APIs between layers and true external consumers.
2. Pick one small capability, such as Order.
3. Bring the controller, application service, domain logic, and repository into the same deployable Order Service.
4. Preserve internal interfaces so modules remain separated by responsibility.
5. Consolidate configuration, telemetry, and health checks under one owner.
6. Preserve public contracts for external consumers.
7. Canary/route a portion of traffic to the new deployable.
8. Compare responses, DB writes, and SLOs.
9. Decommission the old layer services once all consumers have migrated.

Controllers and repositories can remain in separate modules/packages. Refactoring changes only network and deployment boundaries—it does not require collapsing code into one giant class.

## 27. Strangler Pattern and Routing Migration

The strangler pattern allows gradually replacing part of a legacy system:

~~~text
                 API Gateway
                      |
             Routing / Feature Flag
                /           \
               v             v
        Legacy table API   New Order Service
               |             |
               +---- data ---+
                 migration
~~~

Key conditions:

- Only one authoritative source for each write path at any given time.
- Consistent read/write routing by key or cohort.
- A mechanism to reconcile outcomes between old and new.
- No ad-hoc dual writes; if needed, use outbox/reconciliation.
- Rollback routing and schema compatibility.
- Telemetry to detect discrepancies.
- Clear criteria for turning off the legacy path.

A feature flag that merely switches endpoints is insufficient if the two sides diverge in state. Migrations must include a data strategy.

## 28. Expand-Contract for Schemas and APIs

A field change can break old consumers if removed immediately. Process:

~~~text
Phase 1: Expand
  Add new field/schema, keep old structure.

Phase 2: Migrate
  New code reads both old and new.
  Backfill data, migrate consumers.

Phase 3: Verify
  Compare traffic, data, error rates, and consumer usage.

Phase 4: Contract
  Remove old field only after the deprecation window.
~~~

This reduces synchronized releases. For databases, consider DDL locks and downtime. For events/APIs, enforce compatibility policies and contract tests. For business semantics, adding a field is not automatically compatible if its meaning changes.

## 29. Dual-Read, Dual-Write, and Data Migration

**Dual-read** can be used temporarily to fall back between old and new sources, provided you define which source is authoritative and how discrepancies are handled.

**Dual-write** is riskier because two sources can diverge when one write succeeds and the other fails. If unavoidable, you need:

- One primary commit source.
- Outbox/change data capture to propagate changes.
- Controlled idempotency and retries.
- A reconciliation job.
- Metrics detecting write gaps.
- Cutover/rollback criteria.
- A plan to sunset dual-write.

Do not treat calling two APIs in the same request as an atomic transaction. A network timeout can leave one side written while the other is unwritten or in an unknown state.

## 30. Evaluating Outcomes After Refactoring

Measure before and after on the same workload type:

| Aspect | Before | Expected outcome |
|---|---|---|
| Hops per use case | Many CRUD service calls | Fewer meaningful boundary calls |
| Release coordination | Many services deployed together | Owner deploys independently when contracts are compatible |
| Data ownership | Multiple services write to the same table | One logical owner for writes |
| Transactions | Partial states hard to handle | Clear internal invariants; distributed workflows use sagas |
| Incident routing | Searching across teams to trace tables | Capability owner receives alerts |
| Change lead time | Lots of waiting | Reduced wait time and handoffs |
| Failure isolation | Failures cascade across many hops | Clear failure behavior and timeouts |
| Observability | Traces cluttered with meaningless technical hops | Traces aligned with user journeys and domain operations |
| Cognitive load | Many tiny services to understand | Team owns a complete capability |
| Cost | Many runtimes/pipelines | More appropriate total lifecycle cost |

Do not expect every metric to improve immediately. Moving to proper service boundaries can increase upfront effort for data migration, contracts, and reconciliation. Evaluate by long-term benefits and transition safety.

## 31. Architecture Tests to Prevent Regression

Architecture tests can protect module boundaries:

- The Order module must not import Payment persistence entities.
- Payment must not access Order repositories.
- Controllers must not call JDBC directly.
- Repositories must reside only in adapter/infrastructure packages.
- The domain model must not depend on web frameworks.
- Cross-context communication goes through public API/event contracts.
- Services must not share credentials with write access across multiple schemas without justification.
- Modules must not import a common module containing unowned domain entities.

Tools like ArchUnit can verify package/class dependencies in Java. Java's module system or Gradle multi-project builds can strengthen boundaries. Tests are only useful if they reflect the intended architecture and run in CI.

Conceptual ArchUnit example:

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainShouldNotDependOnWeb =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("org.springframework.web..");
}
~~~

Syntax and imports must match your ArchUnit version. The example illustrates a single rule; package names alone cannot verify an entire bounded context.

## 32. Observing the System After Boundary Changes

When consolidating layer services, network hops decrease, but you should verify:

- Did end-to-end latency improve?
- Did throughput or connection pools change?
- Does a larger deployable increase blast radius?
- Does the scaling profile still fit?
- Did database contention increase?
- Do capability SLOs accurately reflect user journeys?
- Do logs/traces preserve correlation?
- Are rollbacks compatible with schemas and data?

When extracting a domain service, you also need:

- Service-level SLIs/SLOs and an owner.
- Timeouts/deadlines/retries/circuit breakers.
- API/event contract tests.
- Capacity and dependency monitoring.
- Backup/restore and disaster recovery.
- On-call, runbooks, and escalation.
- Accounting for network, compute, telemetry, and platform costs.

Do not treat moving code into a new repository as finishing the refactor. Runtime boundaries must be genuinely operable.

## 33. Incidents Caused by Poor Decomposition

### 33.1. Order created with missing items

`OrderTableService` commits the header; `OrderItemTableService` times out. There is no shared transaction. The user receives an `orderId`, yet the order has no items.

Improvement: group header and items into Order's transaction boundary; for distributed workflows, use explicit states and compensation. Alerts should measure order completeness, not just HTTP 200.

### 33.2. Repository Service outage halts the entire system

All domain services call a centralized `RepositoryService`. A connection pool change triggers an outage across everything.

Improvement: keep repository adapters inside each owner service or provide database platforms at the infrastructure tier. Do not introduce a remote persistence hop for every query.

### 33.3. Incompatible layer release

`BusinessService` returns a new response field, and an older `ControllerService` fails to parse it. Releases must synchronize, and rollbacks are difficult.

Improvement: if layers lack independent lifecycles, merge the deployable. If a real boundary exists, design versioned contracts and compatibility windows.

### 33.4. Direct database access breaks ownership

Payment directly updates Order status. Order changes its enum and runs a migration, causing Payment to fail silently.

Improvement: Payment emits `PaymentCaptured`; an Order consumer updates state via a domain handler. Consumers must not depend on internal tables.

### 33.5. A CRUD service becomes a bottleneck

All services call `GenericDataService`, exhausting database pools and spiking latency. Nobody knows which queries belong to which domain.

Improvement: establish owners and workloads by domain, separate permissions, query paths, and quotas; never expose a generic database API as a business contract.

## 34. Trade-offs to Consider

| Decision | Benefit | Cost / risk |
|---|---|---|
| One service per table | Code boundaries look simple | Many hops, distributed transactions, CRUD coupling |
| One service per layer | Separates technical concerns | Deploy/network coupling, failure propagation |
| Grouping tables by bounded context | Preserves invariants and ownership | Service may be larger; requires module discipline |
| Modular monolith | Low network overhead, simpler transactions | Shared deploy; requires managing module boundaries |
| Domain microservices | Independent release, scaling, and ownership | Distributed systems, on-call, and contract costs |
| Shared database cluster | Optimizes infrastructure operations | Must separate schemas/roles/owners to prevent shared writes |
| Domain API | Single source of decisions | Runtime dependency and latency |
| Event-driven integration | Reduces temporal coupling | Eventual consistency, replay, duplicates, and schema evolution |

There is no rule saying "more services is better" or "fewer services is better." Optimize total cost across delivery, runtime, reliability, coordination, and cognitive load.

## 35. Review Process for a Service Split Proposal

Before creating a new service, write a short proposal:

1. What is the new capability or bounded context?
2. Which users/consumers need it?
3. Which business invariants reside inside the boundary?
4. What data will belong to the new owner?
5. Which operations require sharing a transaction?
6. What API/event contracts will be published?
7. Can consumers upgrade independently?
8. What are the failure modes, timeouts, retries, and fallbacks?
9. Who owns SLOs, dashboards, runbooks, and on-call?
10. Is there platform capacity to deploy, secure, observe, and recover it?
11. What are the new infrastructure costs and cognitive load?
12. Why are an internal module or modular monolith insufficient?
13. How will data migration and rollback work?
14. What are the 30/60/90-day success criteria?

If data ownership, failure behavior, and on-call cannot yet be answered, clarify domain/module boundaries before splitting the runtime.

## 36. Practical Exercise: Redesigning an E-Commerce Application

### Initial design

An application has these services:

- `CustomerTableService`
- `AddressTableService`
- `ProductTableService`
- `OrderHeaderService`
- `OrderItemService`
- `PaymentTableService`
- `InventoryTableService`
- `ControllerService`
- `BusinessLogicService`
- `RepositoryService`

Every request passes through `ControllerService`, `BusinessLogicService`, and `RepositoryService`, then calls the table services.

### Tasks

1. Group the tables by bounded context.
2. Identify aggregates and invariants for Order, Payment, and Inventory.
3. Propose service boundaries and owner teams.
4. Choose APIs/events for `CreateOrder`, `ReserveInventory`, and `CapturePayment`.
5. Identify internal transactions and saga workflows.
6. List consumers currently writing directly to tables.
7. Propose expand-contract and strangler migrations.
8. Design dashboards/SLOs and incident routing.
9. Identify modules that should remain in the same deployable.
10. Define criteria for when the migration is complete.

### Reference design direction

~~~text
                 API Gateway / BFF
                         |
                     Checkout
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
       Catalog         Order          Payment
                         |
                         v
                     Inventory

Platform capabilities:
  Runtime, CI/CD, secrets, observability,
  database provisioning, message broker
~~~

This diagram is only a starting point. Catalog/Pricing may be split or combined; Checkout may be an orchestration module within Order depending on domain and transaction requirements. What matters is that teams do not write across each other's data.

## 37. Practice Exercises

### Exercise A — Table decomposition

A system has 20 tables and the team proposes 20 microservices. List at least five expected problems, group the tables by domain, and identify authoritative data.

### Exercise B — Layer decomposition

`ControllerService`, `BusinessService`, and `RepositoryService` must release together. Explain why this is a distributed monolith and propose a way to merge the deployable while retaining separation of concerns in code.

### Exercise C — Transaction boundaries

Order header and items must commit atomically. Payment and Inventory have separate databases. Define aggregate boundaries, saga steps, compensations, and unknown-outcome states.

### Exercise D — Shared database

Payment, Order, and Inventory all write to one transactions table. Propose permissions, contracts, migrations, and a plan to block direct writes.

### Exercise E — Intent-driven API design

Replace the CRUD API on the `orders` table with APIs expressing `CreateOrder`, `ConfirmOrder`, `CancelOrder`, and `GetOrderSummary`. Describe validation, idempotency, and error semantics.

### Exercise F — Service boundary decision

An `inventory` table involves reservation, expiry, allocation, and reconciliation logic. Explain why it may merit an `Inventory Service` and which capabilities belong inside that boundary.

### Exercise G — Modular monolith

A 6-person team maintains 8 small services that deploy together. Design a modular monolith with package/module boundaries and architecture tests.

### Exercise H — Strangler migration

Migrate `OrderTableService` to `Order Service` while the legacy system remains running. Design routing, data migration, source of truth, reconciliation, and rollback.

### Exercise I — Chatty API

A screen calls 12 services to render an Order Summary. Identify snapshot data, read models, API composition, and freshness requirements.

### Exercise J — Incident

An order header is created without items because `OrderItemService` timed out. Write triage, mitigation, data repair, root cause, and architectural action items.

### Exercise K — Release coupling

A shared entity library forces 15 services to upgrade simultaneously. Design contract/schema versioning and a plan to decouple domain models from the shared library.

### Exercise L — Measuring results

Propose before/after refactoring metrics: number of hops, wait time, coordinated deploys, incident time-to-owner, data inconsistency, and user journey SLIs.

## 38. Checklist for Spotting Wrong Boundaries

Re-examine the architecture if many of these signs appear:

- Services map directly 1:1 to a table or a CRUD operation.
- A single user action must call many services just to read/write related tables.
- Controller, business logic, and repository run in separate processes yet always deploy together.
- Multiple services write to the same schema or table.
- Consumers know the producer's internal persistence structure.
- Changing an internal field forces multiple services to change.
- A business transaction is routinely split across multiple network requests.
- Business invariants have no clear single owner.
- Small services lack independent SLOs, on-call, or runbooks.
- APIs primarily expose CRUD rather than business intent.
- A shared data service becomes a bottleneck across all domains.
- Incidents spend significant time finding an owner or reconstructing state.
- Teams must understand too many services outside their domain.
- Splitting services increases deployment coordination rather than reducing it.
- The system requires a synchronized release train for routine changes.

No single sign proves the architecture is wrong. Assess frequency, impact, cost, and feasibility of fixing within the current scope.

## 39. Design Principles to Prevent Recurrence

1. Split by capability and bounded context, not by table or code layer.
2. Keep invariants that require shared transactions inside one owner boundary where appropriate.
3. Every logical data set has one authoritative owner for writes.
4. Expose business APIs/events, not internal schemas.
5. Keep controller/application/domain/repository layers inside a service when they lack independent lifecycles.
6. Use contracts/versioning and automated compatibility tests to reduce synchronized releases.
7. Create a new service only when justified by ownership, scaling, security, release, or failure isolation.
8. Design timeouts, retries, idempotency, and reconciliation before distributing workflows.
9. Ensure every service has an owner, SLOs, dashboards, runbooks, and on-call.
10. Use a modular monolith when domain boundaries are unstable or the team does not yet need distributed runtimes.
11. Separate platform capabilities from domain rules; the platform must not become a generic CRUD/business engine.
12. Measure total cost of change and operations, not maturity by microservice count.

## 40. Conclusion

Turning each database table into a service or splitting controller, business logic, and repository into separate processes typically increases network hops, release dependencies, and points of failure. Such a structure mirrors how code is stored or technical tiers are organized, rather than how the business creates value and protects data.

A sound service boundary usually centers on a **bounded context or business capability**: an owning team understands its behavior, manages data and invariants, publishes versioned contracts, operates SLOs, and can change internals independently. Multiple tables can belong to the same service; multiple technical layers can run inside the same deployable; distinct contexts communicate via APIs/events and handle consistency according to contract.

When refactoring, migrate behaviors and write authority in a controlled sequence: establish owners, design contracts, preserve compatibility, shift traffic, reconcile data, and remove legacy paths only after proving the new system is correct. When the benefits of independence do not yet outweigh distributed operations costs, keeping a modular monolith with clear module boundaries is also a sound architectural decision. The goal is to lower total cost of change, keep data accurate, and enable teams to own the full capabilities users actually need.
