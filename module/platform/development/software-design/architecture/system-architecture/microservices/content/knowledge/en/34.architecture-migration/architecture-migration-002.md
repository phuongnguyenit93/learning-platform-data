# Modularizing Before Extracting Processes When Appropriate

> **Topic:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Area:** Architecture Modernization  
> **Goal:** Learn how to clarify module boundaries, data ownership, dependencies, and internal contracts before extracting part of an application into an independent process or service; understand why modularization reduces coupling, how to verify boundaries, and how to choose the right moment to split without turning a hard-to-maintain monolith into an even harder-to-operate distributed monolith.

## 1. Why Modularize Before Extracting Processes?

A monolithic application is typically deployed as a single process, yet internally it can contain multiple domains and modules. When an organization wants to move to microservices, the knee-jerk reaction is often to pick a group of classes, create a new repository, spin up a container, and move the code into a separate service.

That approach can create another process **without clarifying ownership, data, and contracts**. The new modules still depend on internal classes, query a shared database, call each other back and forth, or require synchronized releases. The result is a distributed monolith: a system distributed over the network that remains tightly coupled, while deployment, tracing, retry, timeout, and incident costs increase.

Modularizing first helps uncover meaningful boundaries while the code is still in the same process. Interfaces can be reshaped, dependencies controlled, data ownership separated, and contracts tested at lower cost than once networks and multiple deployment units are involved.

~~~text
Before modularization

+---------------------------------------------------+
|                 Monolithic Application            |
|                                                   |
|  Order code <----> Customer code                  |
|      |                 |                          |
|      +------> Shared database <----- Inventory    |
|      |                 |                          |
|  Billing code <---- Shared utility library        |
|                                                   |
|  Implicit calls, shared tables, hidden coupling   |
+---------------------------------------------------+

After modularization in the same process

+---------------------------------------------------+
|                 Modular Monolith                  |
|                                                   |
|  +-----------+    +-------------+                 |
|  | Order     |--->| Customer    |                 |
|  | Module    |    | Public API  |                 |
|  +-----------+    +-------------+                 |
|       |                                           |
|  +-----------+    +-------------+                 |
|  | Inventory |    | Billing     |                 |
|  | Module    |    | Module      |                 |
|  +-----------+    +-------------+                 |
|                                                   |
|  Explicit interfaces, owned data, checked deps    |
+---------------------------------------------------+

Extract processes only when boundaries are evidenced

Order Process ---> Customer Process
      |
      +----------> Inventory Process
      |
      +----------> Billing Process
~~~

**Modularization is not a decorative prelude to microservices.** It is the process of turning implicit dependencies into explicit contracts so you can tell which parts can change independently, which require coordination, and which should not be split yet.

A well-structured modular monolith can serve as the target architecture for a long time. Process extraction is an option chosen when backed by concrete reasons such as independent scaling, failure isolation, organizational ownership, or security requirements—not a mandatory outcome of modularization.

## 2. Distinguishing Module, Component, Process, and Service

These terms are often used interchangeably, yet they describe different boundaries:

| Concept | Boundary | Characteristics |
|---|---|---|
| Package / namespace | Code organization | Groups classes; does not automatically prevent dependencies |
| Module | Responsibility and API boundary within a codebase | Has interface, implementation, and dependency rules |
| Component | Building block with clear responsibility | May reside in one module or span several modules |
| Process | Independent OS/container execution space | Has separate memory, lifecycle, failure, and resources |
| Service | Business capability provided via a contract | Has owner, APIs/events, operations, and lifecycle |
| Microservice | Small service with independent boundary and ownership | Typically deployed, scaled, and operated independently |

A package named `inventory` does not prove Inventory is an independent module. If Order can import implementation classes, directly modify inventory tables, and call internal static methods, the boundary is unprotected.

Conversely, a module can act as a clear business service even before running in its own process. It can already have:
- A published public interface.
- Internal implementation inaccessible to consumers.
- Data ownership.
- Controlled dependency direction.
- Tests for contracts and invariants.
- An owner and controlled change process.

**Logical boundaries and deployment boundaries do not have to match from day one.** Clarify logical boundaries first, then decide deployment topology based on need.

## 3. Goals of Modularization

A well-modularized module typically achieves:

1. **High cohesion:** behaviors and data serving the same business responsibility stay together.
2. **Low, explicit coupling:** consumers depend only on published interfaces, never on internal implementation.
3. **Clear ownership:** it is clear which team decides semantics, data, and changes.
4. **Data boundary:** the module manages its own data and prevents other modules from modifying it directly.
5. **Controlled dependency direction:** no arbitrary circular dependencies.
6. **Testable contracts:** behavior at the boundary is specified and tested.
7. **Scoped changes:** internal refactoring does not force all other modules to change.
8. **Operability:** resource needs, telemetry, and failure behavior of the module are understood.
9. **Evidenced extractability:** if needed, existing interfaces can shift from in-process calls to network contracts with predictable changes.
10. **No pointless abstractions:** the number of modules and interface layers reflects real responsibilities rather than merely multiplying folders.

The goal is not to maximize the number of modules. An overly tiny module wrapping a single class without distinct ownership can add ceremony without creating a useful boundary.

## 4. Start from Domains and Use Cases, Not Existing Packages

Technical layering such as controller, service, and repository helps organize code, but does not necessarily create business boundaries. Putting all controllers in one module and all repositories in another forces a single business change across multiple packages and creates mutual module dependencies.

Start with capabilities and use cases:
- Catalog and pricing management.
- Inventory and reservation management.
- Order creation and tracking.
- Fee calculation and payment processing.
- Customer account management.
- Delivery and fulfillment tracking.
- Sending notifications.

Then group data, rules, and behaviors that change together. A bounded context may contain multiple use cases while sharing one consistent model.

### 4.1. Using Domain Language to Discover Boundaries

Identical terms do not necessarily carry identical semantics. "Customer" in Sales, Billing, Support, and Fulfillment may describe different roles. Do not create a giant Customer module simply because tables share a `customer_id`.

A domain workshop can capture:
- Actors and business goals.
- Commands or actions.
- Emitted events.
- Invariants to protect.
- Owned data.
- Confusing or overloaded terms.
- Systems/teams currently fulfilling each responsibility.
- Change frequency and conflict hotspots.

### 4.2. Event Storming and Domain Mapping

A simple event flow:

~~~text
Customer places order
       |
       v
OrderRequested
       |
       v
Inventory reserves items
       |
       +-- ReservationRejected
       |
       v
ReservationConfirmed
       |
       v
Payment authorized
       |
       +-- PaymentRejected
       |
       v
OrderConfirmed
       |
       +--> FulfillmentRequested
       |
       +--> CustomerNotified
~~~

The diagram helps reveal:
- Who owns each state?
- Which events represent business facts that have occurred?
- Who only issues commands vs. who confirms outcomes?
- Which steps require synchronous transactions?
- Which steps suit asynchronous processing?
- On failure, who is responsible for compensation or reconciliation?

Do not mechanically treat every event name as a boundary. One event may serve many consumers; ownership belongs to the domain that defines the event's meaning.

## 5. Finding Coupling Signals in Existing Code

Before modifying code, map module-level dependencies and data access points. Look for signs such as:

- Module A imports implementation classes of Module B.
- Multiple modules write to the same table or aggregate.
- Shared utilities contain business logic from multiple domains.
- Static global state is used across modules.
- Circular dependencies between packages/modules.
- One module needs to know another module's internal table structure.
- Consumers read internal fields instead of calling APIs.
- A change frequently touches multiple unrelated groups of classes.
- A test must boot nearly the entire application to verify small logic.
- A module cannot be deployed or rolled back without impacting many parts.

### 5.1. Dependency Graph

Modules can be modeled as nodes and dependencies as edges:

~~~text
Web API
   |
   v
Order Module ------> Inventory Module
   |                       |
   v                       v
Customer Module       Inventory Store
   |
   v
Customer Store

Billing Module ------> Payment Provider
~~~

This illustrates topology, not a suggestion that Order may access Inventory Store. Dependencies should point to a module's public API, never its storage implementation.

### 5.2. Using Static Analysis and Build Graphs

Tooling can help:
- Detect package cycles.
- Find cross-boundary imports.
- Identify modules with no consumers.
- Find classes used across multiple domains.
- Verify modules depend only on other modules' APIs.
- Identify modules with overly wide dependency graphs.
- Find shared mutable state.
- Detect modules whose tests/builds depend on the whole monolith.

Java tooling may include Maven/Gradle module graphs, ArchUnit, jQAssistant, or dependency analysis tools. Pick tools fitting the codebase; there is no need to install all of them. Static analysis results require semantic review, since a valid dependency should not always be blocked.

### 5.3. Do Not Only Count Imports

A module with few imports that calls a shared database procedure may be very tightly coupled. A module with many dependencies through stable interfaces may be looser. Evaluate **cost of change and semantics**, not just edge counts in a graph.

## 6. Defining Public APIs and Internal Implementations

Each module should have a small, stable public surface describing actions consumers may request and guaranteed outcomes.

Example Order Module:

~~~text
order/
  api/
    OrderCommands
    OrderQueries
    OrderCreated
    OrderStatus
  internal/
    application/
    domain/
    persistence/
    adapters/
~~~

Consumers are allowed to call `OrderCommands` or `OrderQueries`. Consumers must not import `internal.persistence.OrderRepository` or manipulate the `orders` table directly.

### 6.1. Module APIs Should Express Use Cases

Example:

~~~java
public interface OrderCommands {
    OrderConfirmation placeOrder(PlaceOrder command);
    void cancelOrder(CancelOrder command);
}

public interface OrderQueries {
    Optional<OrderSummary> findById(OrderId orderId);
}
~~~

The data types here are contracts. They should be small and carry business meaning, not expose ORM entities or framework-specific classes.

### 6.2. Do Not Expose Implementation Details

Avoid making public:
- JPA entities tied to internal schemas.
- Repository interfaces allowing arbitrary queries.
- Shared mutable collections.
- Internal framework-coupled exception classes.
- Connection or transaction manager configurations.
- Table/column names.
- Internal domain services that consumers should not control.

If a public API returns a JPA entity, consumers may inadvertently rely on lazy loading, relationships, and new columns; changing the ORM or schema then becomes a breaking change.

### 6.3. An Interface Alone Does Not Create a Boundary

An interface named `IOrderService` that accepts every table and returns generic objects may be just a wrapper. A real boundary requires:
- Accountable behavior.
- Data ownership.
- Invariants.
- Dependency rules.
- Contracts and tests.
- Consumers blocked from accessing internals.

## 7. Enforcing Dependency Direction

A module structure can enforce:
- Application layer calls domain and ports.
- Adapters implement ports to connect to DBs/APIs.
- Other modules call only the public API.
- Domain does not depend on frameworks or external modules if dictated by the architecture.
- Infrastructure must not import business implementations in reverse.

Example:

~~~text
Order Public API
       ^
       |
Order Application
       |
       v
Order Domain
       ^
       |
Order Adapters implement ports
       |
       +---- Database
       +---- Message Broker
       +---- External Payment API
~~~

The diagram can vary by architecture; what matters is that dependencies are directional and verified.

### 7.1. Dependency Inversion

Domain/application code does not need to know specific JDBC, Kafka, or HTTP client details. It defines ports for its needs; adapters implement those ports.

Example:

~~~java
public interface InventoryReservationPort {
    ReservationResult reserve(ReservationRequest request);
}

public final class PlaceOrderHandler {
    private final InventoryReservationPort inventory;

    public PlaceOrderHandler(InventoryReservationPort inventory) {
        this.inventory = inventory;
    }

    public OrderConfirmation handle(PlaceOrder command) {
        // Validate command, coordinate domain behavior,
        // and use the port without depending on transport details.
        return null; // Pseudocode placeholder for domain-specific logic.
    }
}
~~~

This snippet illustrates a boundary, not a complete implementation. Real code must handle transactions, idempotency, errors, and domain invariants. Ports should belong to the consumer/domain needing the capability, not necessarily placed inside the provider module if doing so creates reverse dependencies.

### 7.2. Avoid Premature Abstraction

Do not create an interface for every class just to make it "easy to split services." Interfaces are useful when expressing contracts, creating meaningful substitution points, or isolating dependencies. A one-implementation interface without a boundary or independent consumer may simply add indirection.

## 8. Data Ownership Is the Most Important Part of Modularization

A module does not truly own its domain if any other module can directly modify its data.

In a modular monolith, modules may share a database server, yet you must distinguish:
- **Shared database infrastructure:** sharing an engine/cluster is possible.
- **Owned schema/tables:** one module is responsible for structure and invariants.
- **Cross-module queries:** via published APIs or projections.
- **Cross-module writes:** via managed commands/APIs or event workflows.
- **Shared transactions:** a signal to re-examine boundaries and business invariants.

Example:

~~~text
One PostgreSQL cluster
  |
  +-- order schema
  |     owner: Order Module
  |
  +-- inventory schema
  |     owner: Inventory Module
  |
  +-- customer schema
        owner: Customer Module

Order code cannot UPDATE inventory tables directly.
Inventory changes its own state and returns a contract result.
~~~

Separate schemas do not protect themselves if all code uses the same database user with write permissions everywhere. Enforcement can be strengthened via DB grants, separate repositories, module APIs, and CI checks.

### 8.1. Do Not Use Shared Entities as Cross-Module Models

If Order, Billing, and Fulfillment all import `CustomerEntity`, adding a field or changing a mapping can impact everyone. Each module should use a purpose-fit representation:
- `CustomerRef`.
- `BillingParty`.
- `DeliveryRecipient`.
- `SupportContact`.

These representations may map to the same person, but that does not mean they must share one class.

### 8.2. Modules Can Own Read Projections

A module needing to display information from another module may maintain an authorized projection to optimize queries, provided it defines:
- Explicit field contract.
- Source/version.
- Update rules.
- Eventual consistency semantics.
- Deletion/correction propagation.
- Owner and retention.

A projection is not a license to copy an entire table freely. It is a purposeful copy governed by a contract.

### 8.3. Cross-Module Transactions

If a use case needs to update two schemas within the same process, a shared DB transaction can temporarily be used. However, ask:
- Is there an invariant that truly requires an atomic update?
- Are two modules actually owning the same aggregate?
- Can the workflow be split into reservation/confirmation with compensation?
- When moving to separate processes, will semantics change?

Do not rush to replace every transaction with async events. Yet do not keep a cross-domain transaction solely because code currently shares a process, if future boundaries need independence.

## 9. Rules Against Circular Dependencies

Circular dependencies prevent modules from changing independently. Example:

~~~text
Order Module ---> Customer Module
     ^                 |
     |                 v
     +------------- Notification Module
~~~

A cycle can force builds/tests/deployments to understand multiple modules at once. Remedies:
- Clarify which capability belongs to which domain.
- Move the interface to the consumer that needs it.
- Use domain events for notifications after something has occurred.
- Create a small shared kernel only when semantics are genuinely stable and shared ownership is accepted.
- Extract orchestration into an application/workflow module when it has distinct responsibilities.
- Eliminate "shared" utilities containing domain logic.

Not every import cycle can be fixed with events. If two modules always require a single transaction/invariant, they may not yet be two independent boundaries.

### 9.1. Checking Dependency Cycles in CI

An architecture test can verify that Module A does not depend on Module B's internals, or that the graph has no cycles. Tests should reflect owned boundaries rather than blindly banning all dependencies.

When exceptions exist, document the reason, scope, and review plan. Never leave suppression annotations indefinitely unmanaged.

## 10. Standardizing Build and Repository Structure

A modular monolith can be organized as a Maven multi-module build:

~~~text
commerce/
  pom.xml
  app/
    pom.xml
  order-api/
    pom.xml
  order-impl/
    pom.xml
  inventory-api/
    pom.xml
  inventory-impl/
    pom.xml
  customer-api/
    pom.xml
  customer-impl/
    pom.xml
~~~

Or Gradle multi-project:

~~~text
commerce/
  settings.gradle
  app/
  modules/
    order/
      api/
      implementation/
    inventory/
      api/
      implementation/
    customer/
      api/
      implementation/
~~~

These are two options, not mandatory layouts. You can start with a single build and package boundaries, then extract build modules when needed. The goal is enforcing dependencies and fast builds, not maximizing artifact counts.

### 10.1. Choosing Moderate Granularity

An overly large module may bundle unrelated domains; overly tiny modules create dozens of API modules and unnecessary build dependencies.

Evaluate:
- Can a group of responsibilities be clearly described?
- Do the classes change together?
- Is there a clear owner?
- Does it have distinct data and invariants?
- What APIs do consumers need?
- Is there a future reason for independent scaling/deployment?
- Does the module have too many cross-cutting dependencies?

One bounded context may contain multiple packages; one build module may hold several components. Do not force one bounded context = one Maven artifact = one microservice in every case.

## 11. Standardizing Internal Contracts Before Introducing Networks

In-process calls are fast and avoid serialization. Once processes are split, hidden assumptions surface:
- Calls can time out.
- Responses can be lost even after the server processed the request.
- Callers can retry and create duplicates.
- Payloads require versioning.
- Network latency and partial failures emerge.
- Authentication/authorization must cross boundaries.
- Schema evolution requires backward compatibility.

Therefore, module APIs should be designed with sufficiently clear semantics:
- Commands and queries are distinct.
- Input validation and error classification.
- Idempotency for side-effecting commands.
- Deadline/timeout expectations.
- Pagination/size limits.
- Consistency guarantees.
- Event publication semantics.
- Data classification and consumer purpose.

You do not need to simulate a network for every method. However, use cases likely to become service boundaries should avoid relying on mutable objects, thread-locals, shared transactions, or framework exceptions that cannot be expressed over a contract.

### 11.1. Command/Query Separation at an Appropriate Level

Example:
- `PlaceOrder` is a side-effecting command.
- `FindOrderSummary` is a query.
- `OrderConfirmed` is an event describing what happened.

Avoid a generic `process(data)` method that reads, writes, emits events, and returns arbitrary states all at once. Clear contracts help consumers understand semantics, enable testing, and simplify later transport changes.

### 11.2. Error Contracts

Distinguish:
- Validation/business rejections.
- Resource not found.
- Conflicts or invalid state transitions.
- Authentication/authorization failures.
- Dependency unavailable/timeouts.
- Unexpected internal failures.

When splitting processes, in-JVM exceptions cannot cross the network unchanged. Define error codes/domain results and retryability. Never infinitely retry permanent business errors such as `OUT_OF_STOCK`.

## 12. Extracting Gradually via Adapters Instead of Full Rewrites

A useful strategy is keeping the module boundary stable and swapping implementations behind the interface.

~~~text
Before extraction

Order Module
    |
    v
InventoryReservationPort
    |
    v
LocalInventoryAdapter
    |
    v
Inventory Module (same process)


After extraction

Order Module
    |
    v
InventoryReservationPort
    |
    v
RemoteInventoryAdapter
    |
    v
Inventory API (separate process)
~~~

The consumer continues depending on the same port; only the adapter switches from a local call to an HTTP/gRPC/message client. This minimizes refactoring scope, though **it does not mean every local method should become a remote API**. Only use cases with suitable contracts and failure semantics should be migrated.

### 12.1. Anti-Corruption Layer

Adapters can translate between internal models and external contracts:
- Domain value objects ↔ wire DTOs.
- Domain errors ↔ HTTP/gRPC errors.
- Local transaction context ↔ request deadlines.
- Internal IDs ↔ public opaque references.
- Event semantics ↔ schema versions.

The translation layer keeps the domain free from framework/network dependencies and lets providers change implementations without cascading changes.

### 12.2. Do Not Let Adapters Become a Service Locator

A generic interface like `invoke(serviceName, methodName, payload)` hides dependencies and loses type safety. Use capability-focused ports and concrete adapters so consumers explicitly know which capabilities they depend on.

## 13. Testing Boundaries Before Extraction

A multi-layered test suite:

| Test type | What to verify |
|---|---|
| Unit tests | Module domain rules and invariants |
| Module integration tests | Module API and implementation work together properly |
| Architecture tests | Dependency direction, no cycles, internal package isolation |
| Contract tests | Consumer and provider agree on behavior/schema |
| Persistence tests | Mapping, transactions, migrations, and data ownership |
| Workflow tests | Saga/transaction behavior across modules |
| Performance tests | Query counts, latency, and resource profiles |
| Failure simulation | Timeouts, duplicate commands, dependency unavailability |
| Security tests | Authorization, tenant isolation, data minimization |
| Migration tests | Old/new versions operating together during rollout |

You do not need to run every test on every commit if cost is prohibitive; however, contract and architecture rules can run frequently, while full workflow/performance/failure tests run in appropriate pipelines.

### 13.1. Internal Tests Must Not Depend on Implementation Details

Consumer tests should call public APIs and assert behavior, not mock private repositories or assert another module's table names. If tests require knowledge of internals, the boundary is likely being breached.

### 13.2. Testing Data and Side Effects

Especially for commands:
- Sending the same idempotency key twice does not create two reservations/payments.
- Duplicate events do not apply side effects repeatedly.
- Out-of-order events do not regress state incorrectly.
- Rollback/compensation handles uncertain states.
- Projections update versions accurately.
- Deletion/correction propagation works.
- Errors do not lose data or report false success.

## 14. Putting Architecture Fitness Functions into CI

Boundary rules should have automated enforcement:
- Module A does not import Module B internals.
- No cycles between bounded contexts.
- Public APIs do not expose persistence entities.
- Domain packages do not depend on web/frameworks if that is an adopted principle.
- Event schemas have compatibility checks.
- API diffs detect breaking changes.
- Modules do not use shared database repositories outside the owner.
- No secrets/PII in events or log fixtures.
- Module builds/tests can run independently within appropriate scope.

For example, using ArchUnit:

~~~java
@AnalyzeClasses(packages = "com.example")
class ModuleBoundaryTest {

    @ArchTest
    static final ArchRule order_must_not_depend_on_inventory_internal =
        noClasses()
            .that().resideInAPackage("..order..")
            .should().dependOnClassesThat()
            .resideInAPackage("..inventory.internal..");
}
~~~

This snippet illustrates the idea and must have packages/rules adjusted to the ArchUnit version. It does not prove complete module boundaries: reflection, SQL, shared databases, and runtime configuration can create coupling invisible to import checks.

### 14.1. Fail Fast or Warn?

- Security, data ownership, or contract-breaking violations: usually require blocking.
- Minor convention violations: can warn during transition phases.
- Legacy exceptions: require owner, ticket/ADR, scope, and expiration date.
- New rules: run in report mode first, evaluate false positives, then enable enforcement on a roadmap.

Do not enable an architecture rule across an entire legacy codebase and block all releases without a migration plan. Conversely, do not leave warnings indefinitely unmanaged.

## 15. Standardizing Database Migrations and Schema Ownership

A module owning data must also own schema changes:
- Migration scripts.
- Indexes and constraints.
- Data migrations.
- Backup/restore assumptions.
- Performance profiles.
- Retention/deletion.
- Version compatibility with old/new code.

If multiple modules run migrations against a shared schema without an owner, one release can break another module.

### 15.1. Expand-and-Contract for Schemas

~~~text
Phase 1: Expand
  Add new column/table/index
  Keep old readers and writers working

Phase 2: Migrate
  Dual-read or dual-write where necessary
  Backfill in bounded batches
  Validate data and switch consumers

Phase 3: Contract
  Remove old field/index only after no consumer needs it
~~~

Dual-writes can introduce consistency issues; if used, include reconciliation and metrics. Do not maintain two sources of truth long-term without defining the authoritative source of truth.

### 15.2. Migrations While Still a Single Process

Even a modular monolith must support old code and new schemas during rolling deployments across multiple instances. Use migrations that execute safely in sequence with a clear rollback/forward-fix plan.

### 15.3. Standardizing Data Access Boundaries

Another module needing data from an owner can:
- Call a public query API.
- Subscribe to events and build a minimal projection.
- Use an approved reporting/read model.
- Share a read-only schema with a clear contract in exceptional cases.

Never allow direct table access simply because "it's the same database so it's faster" without assessing coupling and ownership.

## 16. When Is a Module Ready for Process Extraction?

There is no single magic number, but strong signals include:

**Domain clarity**
- Clear responsibilities and domain language.
- Owned invariants.
- No need to directly modify another module's data.

**Interface stability**
- Small public API with defined semantics and versioning.
- Inventoried consumers.
- Evidenced contract tests.
- Defined error/idempotency/timeout behavior.

**Data autonomy**
- Module owns its schema or data store.
- Migrations and backups have an owner.
- Cross-module data needs are resolved via APIs/events/projections.
- No hidden shared writes.

**Operational readiness**
- Defined SLOs/SLIs and dashboards.
- Logs/traces/correlation IDs in place.
- Runbooks, alerts, on-call owner ready.
- Deployment/rollback and resource budgets established.
- Behavior under slow/failing dependencies understood.

**Organizational readiness**
- Capable team or owner assigned.
- Post-extraction operational accountability accepted.
- Platform/support budget available.
- Rationale for extraction agreed upon.

**Business/technical benefit**
- Distinct scaling needs.
- Failure isolation/security isolation benefits.
- Practical release autonomy.
- Suitable legal/regional constraints.
- Benefits outweigh network and operational costs.

### 16.1. 100% Across All Criteria Is Not Mandatory

Some criteria are hard guardrails, such as security, data ownership, and correctness. Others can be improved post-extraction, provided mitigations and owners exist. Classify risks:
- Unacceptable if missing.
- Temporarily acceptable with compensating controls.
- Can be refined later due to low blast radius.
- Not required for this use case.

## 17. When Should You Not Extract Yet?

Keeping modules in the same process generally makes sense if:
- Two parts always require a shared atomic transaction.
- The domain model is still volatile and boundaries are unclear.
- The parts change together.
- There is no independent owner/team to operate it.
- Workloads do not yet require distinct scaling.
- Splitting adds latency and failure modes without solving a problem.
- Basic monitoring, deployment, and incident capabilities are missing.
- Shared data access has not been resolved.
- The new service would just be a CRUD facade around the same tables.
- Internal APIs lack semantics, error handling, and idempotency.
- The organization lacks capability to handle distributed tracing and on-call.

Not extracting right now is not a failure. A modular monolith with clean boundaries keeps options open without incurring distributed process costs prematurely.

## 18. Benefits and Costs of a Process Boundary

| Potential benefits | Associated costs/risks |
|---|---|
| Independent scaling | Network, deployment, and resource overhead |
| Failure isolation | Partial failures, timeouts, retries |
| Independent team ownership | On-call, skills, and operational toil |
| Separate security boundary | Identity, mTLS, secret rotation |
| Independent releases | Versioning, compatibility, and migrations |
| Separate runtime/storage | Data synchronization and consistency |
| Smaller blast radius | Distributed tracing and incident coordination |
| Tailored technology choices | Supply chain, patching, platform support |
| Independent deploy/rollback | Backward/forward compatibility |
| Data partitioning capability | Complex cross-service queries/transactions |

Benefits materialize only when the organization actually leverages the boundary. A service with its own database that lacks an owner, lacks SLOs, and still releases in lockstep may only increase cost.

### 18.1. Minimum Cost Model

Before extracting, estimate:
- Runtime/container and memory overhead.
- Network calls and data serialization.
- Database connections, storage, and replication.
- Brokers, retry/DLQ, schema registry.
- Logging, metrics, tracing.
- Build/deploy pipelines.
- Security scanning, secrets, and IAM.
- On-call/support time.
- Migration/backfill.
- Failure handling and reconciliation.

Compare against benefits:
- Reduced lead time.
- Reduced shared release coupling.
- More cost-effective scaling.
- Smaller blast radius.
- Stronger security isolation.
- Clear team ownership.

Exact upfront figures for every item are not required; state assumptions, ranges, and how to validate post-rollout.

## 19. Incremental Extraction Strategies: Strangler and Branch by Abstraction

### 19.1. Branch by Abstraction

Establish a stable interface first, migrate callers to it, then swap implementations:
1. Identify the use case to extract.
2. Create ports/interfaces and DTOs.
3. Wrap the old implementation in an adapter.
4. Migrate callers to the interface.
5. Run contract/behavior tests.
6. Add a remote adapter alongside.
7. Route traffic via feature flags/canary.
8. Compare results and shift gradually.
9. Remove the old implementation when safe.

This avoids big-bang rewrites and preserves a rollback path.

### 19.2. Strangler Pattern

A facade or routing layer migrates capabilities one by one to a new implementation:

~~~text
Clients
   |
   v
Stable Facade / API
   |
   +----> Legacy implementation
   |
   +----> New service
~~~

Initially some requests go to legacy and some to the new service. Once migration finishes, remove the legacy path. Ensure two places do not both execute a side effect and that the source of truth is clear.

### 19.3. Avoiding Uncontrolled Dual-Writes

If the application writes to both the old and new databases on the request path, one write may succeed while the other fails. Options include:
- Outbox + CDC.
- Backfill and reconciliation.
- Idempotent consumers.
- Versions/timestamps with reliable semantics.
- Shadow reads.
- Cutover by key/tenant when feasible.
- A rollback plan identifying the source of truth.

Do not assume two databases commit simultaneously simply because code calls both. A distributed transaction can be designed, but it carries its own costs and failure semantics.

## 20. Step-by-Step Example: Extracting Inventory from a Monolith

### Current State

~~~text
Monolith
  OrderController
  OrderService
  InventoryRepository
  InventoryService
  CustomerService
  PaymentService
  SharedDatabase
~~~

OrderService calls InventoryService internally, yet also updates the inventory table directly. Another batch job deducts stock directly. InventoryService lacks a clear owner.

### Step 1 — Define Invariants and Source of Truth

Inventory owns:
- SKU/location stock.
- Reservation state.
- No-oversell rules.
- Reservation expiry/cancellation.
- Stock adjustment audits.

Order only sends reserve/release/confirm commands and receives results.

### Step 2 — Create a Public API

~~~java
public interface InventoryReservations {
    ReservationResult reserve(ReserveStock command);
    void release(ReleaseReservation command);
    void confirm(ConfirmReservation command);
}
~~~

DTOs include quantity, SKU, location, order reference, idempotency key, and required semantics. Do not expose `InventoryEntity`.

### Step 3 — Move All Writes to the Owner

- Order stops updating the inventory table.
- Batch jobs call the Inventory API or become jobs owned by Inventory.
- Admin adjustments go through audited commands.
- Read models are explicitly provided if needed.

### Step 4 — Check Dependencies

- Forbid importing Inventory internals.
- Forbid querying inventory tables from other modules.
- Test against overselling under concurrent requests.
- Test duplicate reserve commands.
- Verify transaction and event semantics.

### Step 5 — Measure Baselines

- Reservation p95/p99.
- Lock waits and DB throughput.
- Oversell/duplicate rate.
- Rate of stuck releases/cancellations.
- Deployment lead time for stock-related changes.
- Number of teams requiring coordination.

### Step 6 — Decide Whether to Extract a Process

If Inventory has an independent load profile, needs different scaling, and has an owner plus operational readiness, an Inventory process can be created. If not, keeping it in a modular monolith remains a strong choice.

### Step 7 — Build Remote Adapter and Roll Out

Order continues calling the interface. An HTTP/gRPC adapter replaces the local adapter. Canary under controlled traffic; idempotency keeps side effects safe, with timeouts/retries matching the contract. Compare latency, correctness, and failures.

### Step 8 — Transfer Data Ownership

Migrate data, backfill, validate, switch reads/writes, and keep a rollback window. Remove shared writes once verified no consumers remain.

**Expected outcome:** Inventory becomes an owned domain before becoming a deployment unit. Process extraction is merely a topology change on an already standardized boundary.

## 21. Example Modular Java Project Structure

An illustrative layout:

~~~text
src/
  main/
    java/
      com.example.app/
        bootstrap/
        order/
          api/
          application/
          domain/
          internal/
            persistence/
            messaging/
        inventory/
          api/
          application/
          domain/
          internal/
            persistence/
            messaging/
        customer/
          api/
          application/
          domain/
          internal/
            persistence/
            messaging/
  test/
    java/
      architecture/
      order/
      inventory/
~~~

Depending on the framework, module boundaries can be enforced via the Java module system, Maven/Gradle subprojects, or package-level architecture tests.

### 21.1. Public API and Implementation Visibility

With Java modules (JPMS), you can export API packages and keep internal packages unexported. With Maven/Gradle, you can separate `api` and `implementation` artifacts. With package conventions alone, architecture tests are needed to prevent cross-module internal imports.

Each approach has trade-offs:
- JPMS enforces encapsulation at runtime/build time but requires module system configuration.
- Build subprojects enforce dependencies more strictly but add build complexity.
- Package conventions are simple but rely on tests/linting.
- One repository with module ownership may suffice initially.

### 21.2. Do Not Overuse a Shared-Kernel Module

A shared kernel should contain only stable concepts jointly owned by contexts. If it becomes a dumping ground for every DTO, utility, enum, and entity, it turns into a central dependency causing every change to ripple widely.

Prefer small, intentional duplication at boundaries over tight coupling just to avoid a few lines of mapping.

## 22. Evaluating Module Boundaries Using Real Changes

A helpful exercise is picking 3–5 recent changes and checking:
- Which modules were modified?
- Which teams had to coordinate?
- Did a shared schema have to change?
- Which tests had to be updated?
- Which deployments had to be synchronized?
- What incidents/risks could arise?
- Which implementation-detail changes leaked outward?

If a supposedly independent module requires editing 5 other modules for every feature, possibly:
- Boundaries are wrong.
- APIs are too low-level.
- Domain ownership is blurry.
- Shared data models are too large.
- Event semantics are unstable.
- Orchestration is placed in the wrong spot.

### 22.1. Change Coupling

You can measure how often two modules change together across related commits/PRs. This is only a suggestive signal: a large refactoring PR may touch multiple modules without proving runtime coupling. Combine with dependency graphs, issue/feature mapping, and team interviews.

### 22.2. Consumer Count and API Stability

A public API with 20 consumers is not necessarily wrong, though changing it carries high coordination cost. Options:
- Split contracts by use case.
- Add adapters.
- Reduce consumer reliance on unnecessary fields.
- Use events/projections for certain read use cases.
- Keep old APIs during migration windows.
- Prevent consumers from accessing internal schemas.

## 23. Decisions to Record in ADRs

When standardizing boundaries with broad impact, an ADR should record:
- Current problem and evidence.
- Proposed module/domain.
- Invariants and data ownership.
- Public APIs/events.
- Dependency direction.
- Affected consumers.
- Transaction/consistency semantics.
- Failure/timeout/idempotency behavior.
- Current and target deployment topology.
- Migration/backfill/rollback.
- SLOs and observability.
- Security/data classification.
- Costs and trade-offs.
- Decision-makers, owner, and review date.

Not every package needs an ADR. Focus on hard-to-reverse decisions, cross-team impacts, or data boundary changes.

## 24. Signals to Stop and Redesign

During modularization or extraction, pause and re-evaluate if:
- Module APIs have hundreds of generic methods.
- Every module imports the shared kernel.
- A module cannot be tested without starting the entire application.
- Multiple modules write to the same aggregate.
- One command requires synchronous calls across too many services.
- A simple change forces bulk releases.
- Remote adapters pass internal entities verbatim.
- Retries create duplicate side effects.
- Read projections lack versions or reconciliation.
- Modules lack owners/on-call after extraction.
- Tracing/incident costs rise without business benefit.
- Service counts rise while lead time, reliability, and unit cost worsen.

Do not force finishing extraction merely because it is on a roadmap. Stopping at a modular monolith can capture most boundary benefits.

## 25. Anti-Patterns When Modularizing and Extracting

**Splitting by technical layers:** creating separate Controller Services and Repository Services forces every business change across multiple processes. Split by domain/capability and ownership.

**One class = one module:** overly fine granularity complicates dependency graphs and builds. Modules must have meaningful responsibilities.

**Only renaming packages:** code still accesses shared tables, static state, and internal classes. Enforce interface/data boundaries.

**Ownerless shared database:** teams overwrite each other's schemas, migrations, and invariants. Assign owners and restrict write privileges.

**Exposing ORM entities:** storage models become public APIs. Use semantic DTOs/contracts.

**A giant shared kernel:** every domain depends on the same model and release. Keep shared concepts small and stable.

**Extracting processes before understanding transactions:** turning calls into network hops while assuming atomicity. Define sagas, compensation, and consistency first.

**Big-bang rewrite:** replacing domain, data store, and API simultaneously. Use branch by abstraction, strangler pattern, and incremental migration.

**Unreconciled dual-writes:** two data sources diverge after failures. Use outbox, idempotency, and reconciliation.

**Turning every method into an HTTP endpoint:** creates chatty networks and overly granular APIs. Choose coarse-grained, semantic use cases.

**Assuming local and remote calls are equivalent:** remote calls involve latency, timeouts, duplicates, and partial failures. Design adapters/failure contracts.

**Extracting ownerless services:** nobody handles on-call or schema stewardship. Extract only with clear ownership and operational capacity.

**Optimizing module count:** splitting packages just to report progress. Evaluate coupling, change scope, and outcomes.

**Relying solely on static analysis:** clean import graphs can still hide shared DB queries or shared event payloads. Combine runtime/data/operational evidence.

**No migration plan:** discovering legacy consumers or corrupted data only after cutover. Maintain inventories, shadow validation, and rollbacks.

## 26. Exercise: Modularizing Catalog Before Extraction

A monolith contains:
- `ProductController`.
- `ProductService`.
- `PriceService`.
- `InventoryService`.
- `SearchRepository`.
- A product table updated by multiple modules.
- A search index receiving full product objects.
- A batch job modifying prices directly.
- Some APIs returning JPA entities.

The team wants to extract Catalog into a new service.

### Questions

1. Which invariants and data does Catalog own?
2. Is Price in the same bounded context as Catalog or a separate capability? What evidence is needed?
3. Should Inventory modify the product table?
4. Which fields does Search need, and does it need all PII/internal fields?
5. Which APIs represent public use cases, and which are merely repository access?
6. Which transactions currently cross domains?
7. Which consumers depend on JPA entities or column names?
8. How should the batch job be moved back to its owner?
9. Should the Catalog process be extracted first, or should modularization/contract tests come first?
10. Which metrics confirm that extraction delivers value?

### Suggested Solution Direction

- Map data ownership and invariants before choosing deployment topology.
- Separate product catalog facts, pricing rules, and inventory availability by true semantics; do not assume everything belongs in one module just because it appears on the same product page.
- Ban cross-module direct writes; batch jobs call the owner API/commands.
- Create minimal, versioned DTO/event projections for Search with invalidation/rebuild policies.
- Replace public JPA entities with contract DTOs.
- Verify dependency graphs, module tests, and cross-module transactions.
- Measure change coupling, catalog p99, search freshness, release lead time, data mismatches, and operational costs.
- Extract a separate process only if scaling/release/isolation is needed and an owner, SLOs, and runbooks are in place.

## 27. Phased Implementation Roadmap

### Phase 1 — Discover

- Select a domain with a clear pain point.
- Build dependency graphs and data maps.
- Identify use cases, invariants, owners, and consumers.
- Measure baselines: change scope, latency, incidents, query/data access.
- Document hidden coupling and risks.

### Phase 2 — Define Boundaries

- Define public APIs and internal packages.
- Assign data owners and schema/table ownership.
- Classify commands, queries, and events.
- Establish dependency direction.
- Define error, idempotency, and consistency rules.
- Align contracts with relevant consumers.

### Phase 3 — Enforce Inside the Monolith

- Establish module/package/build boundaries.
- Migrate consumers to public APIs.
- Remove direct imports and direct table writes.
- Decouple DTOs from ORM entities.
- Add architecture tests and contract tests.
- Resolve circular dependencies.
- Organize migrations and data tests.

### Phase 4 — Prove Modularity

- Deliver several changes confined within the module.
- Verify module tests/builds can run independently within appropriate scope.
- Validate data ownership.
- Measure cross-module change coupling.
- Simulate dependency failures through adapters.
- Assess SLOs, security, and operational readiness.

### Phase 5 — Decide Extraction

- Write an ADR with concrete rationale.
- Compare keeping the same process vs. extracting a process.
- Account for network, deployment, observability, and on-call costs.
- Confirm team owner and capacity.
- Choose rollout/migration/rollback strategies.
- Set success criteria and a review date.

### Phase 6 — Extract Gradually

- Build the new service/adapter.
- Backfill and validate data.
- Canary traffic.
- Monitor correctness, latency, failures, and costs.
- Gradually switch reads/writes per the source-of-truth plan.
- Retire the old implementation once evidenced.
- Update service catalogs, contracts, and runbooks.

## 28. Pre-Extraction Checklist

1. **Domain:** Are responsibilities and terminology consistent, with clear invariants?
2. **Ownership:** Is a single team accountable for code, data, deployment, and on-call?
3. **Cohesion:** Do behaviors/data that change together reside within the boundary?
4. **Public API:** Do consumers depend only on a small, stable contract?
5. **Internal encapsulation:** Are cross-module imports of implementations or ORM entities prevented?
6. **Dependency graph:** Are there no cycles or unapproved hidden dependencies?
7. **Data ownership:** Does one owner control write paths, schemas, and migrations?
8. **Cross-module access:** Are queries/writes routed via contracted APIs/events/projections?
9. **Transactions:** Are atomicity, sagas/compensation, and consistency understood?
10. **Contract semantics:** Are errors, timeouts, idempotency, pagination, and versioning clear?
11. **Compatibility:** Can old/new consumers/providers coexist during rollout?
12. **Testing:** Are unit, module, architecture, contract, persistence, and failure tests in place?
13. **Observability:** Are SLOs, traces, metrics, log redaction, dashboards, and alerts ready?
14. **Security:** Are identity, authorization, secrets, tenant isolation, and data minimization enforced?
15. **Capacity:** Are load, concurrency, rate limits, connection pools, and headroom sized?
16. **Operations:** Are runbooks, on-call, deploy, rollback, readiness, and graceful shutdown ready?
17. **Migration:** Are backfill, shadow reads, reconciliation, cutover, and rollback planned?
18. **Benefit:** Are scaling/failure/release/security isolation benefits articulated?
19. **Cost:** Are network, infra, monitoring, cognitive load, and support costs accounted for?
20. **Review:** Are success criteria, owner, deadline, and keep/merge/re-split triggers defined?

## 29. Key Takeaways

- **Modularizing before extracting processes turns implicit dependencies into explicit boundaries**, reducing the risk of creating a distributed monolith.
- **Modules are defined by responsibilities, invariants, ownership, and contracts**, not merely by packages or class counts.
- **Public APIs must hide implementations**; consumers must not access internal classes, ORM entities, or another module's database tables.
- **Data ownership is foundational:** a module owns the write path, schema, migrations, and correctness of its data.
- **Dependency direction, cycle checks, and architecture tests** turn boundaries into verifiable rules.
- **Local calls and remote calls have different failure semantics.** Clarify timeouts, retries, idempotency, consistency, errors, and event behavior before splitting.
- **Branch by abstraction and the strangler pattern** allow gradual transitions while preserving rollback paths and clear sources of truth.
- **Not every module needs to become a microservice.** Keeping a modular monolith is a mature choice when a process boundary does not yield benefits outweighing its costs.
- **Split only with clear rationale and evidence:** independent scaling, failure/security isolation, release autonomy, or real ownership benefits.
- **Measure outcomes after every step:** change coupling, lead time, reliability, correctness, operational toil, and unit costs; service count is merely an inventory number.
