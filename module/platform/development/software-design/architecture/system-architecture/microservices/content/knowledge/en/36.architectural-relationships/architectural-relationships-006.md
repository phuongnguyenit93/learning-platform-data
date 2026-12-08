# Modular Monoliths and Microservices in a Hybrid Architecture

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a modular monolith from microservices at the levels of source code, data, processes, deployment, and ownership.
2. Explain why a system can combine both models rather than forcing every capability into a single application or splitting every one into separate services.
3. Design module boundaries aligned with bounded contexts, business capabilities, ownership, and change lifecycles.
4. Identify which modules belong in the same process and which have strong enough reasons to be extracted into microservices.
5. Design communication between internal modules and remote services while avoiding turning in-process calls into unnecessary network dependencies.
6. Manage transactions, database ownership, events, API contracts, read models, and consistency in a hybrid architecture.
7. Apply the strangler pattern, branch by abstraction, and expand–migrate–contract for controlled incremental transitions.
8. Organize builds, tests, deployments, observability, security, and on-call for both modular applications and independent services.
9. Evaluate costs, risks, scalability, and organizational benefits before splitting or merging a capability.
10. Build an evidence-based architectural evolution roadmap rather than targeting an arbitrary microservice count.

A hybrid architecture can keep most domains inside a **modular monolith** while deploying selected capabilities with clear independence needs as microservices. This approach lets deployment boundaries follow each system part's actual requirements.

## 1. Two Models and Their Differences

A **Modular monolith** is an application deployed as a single unit, yet its codebase is partitioned into modules with clear responsibilities, interfaces, and dependency rules. Modules typically run in the same process and may share transactions or a database managed per module.

**Microservices** are services with separate runtime boundaries, typically owning their data and deployed independently. They communicate via APIs, RPC, events, or message brokers; each service must handle network failures, version compatibility, and distributed data.

~~~text
MODULAR MONOLITH

             One application process
  +-------------------------------------------+
  |  Catalog Module  | Order Module            |
  |  - API           | - Use cases             |
  |  - Domain        | - Domain                |
  |  - Persistence   | - Persistence            |
  |------------------+-------------------------|
  |  Billing Module  | Customer Module         |
  |  - API           | - API                   |
  |  - Domain        | - Domain                |
  +-------------------------------------------+
             One deployable artifact


HYBRID ARCHITECTURE

  +-----------------------------+
  | Commerce Modular Monolith    |
  |                              |
  | Order Module                 |
  | Customer Module              |
  | Support Module               |
  +---------------+--------------+
                  |
             API / Events
                  |
       +----------+-----------+
       |                      |
       v                      v
  Catalog Service        Payment Service
  own deployment         own deployment
  own data boundary      own data boundary
~~~

The core difference is not directory naming. It lies in process, data, communication, deployment, and operational responsibility boundaries.

| Aspect | Modular Monolith | Microservices |
| --- | --- | --- |
| Runtime | Multiple modules in one process | Multiple processes/services |
| Deployment | Usually one artifact | Separate artifact per service |
| Internal communication | Function/interface calls | HTTP, gRPC, events, or messages |
| Transactions | Can use local transactions | Usually require distributed workflows |
| Data ownership | May share a DB but needs module ownership | Services own separate data |
| Failure modes | Process failure can impact multiple modules | Partial and network failures occur |
| Scaling | Typically scale application; workers can split | Each service can scale independently |
| Testing | Module/component tests in one app | Contract/integration tests across services |
| Operations | Fewer runtime units | Many deployable units and dependencies |
| Autonomy | Module boundaries in code | Independence across code, data, and deployment |

A modular monolith can be well-structured and easy to evolve. A microservices system can remain tightly coupled if every change must release simultaneously or services access each other's databases.

## 2. What Is a Hybrid Architecture?

A hybrid architecture uses different deployment styles for different capabilities. For example:
- Order, Customer, and Support sit inside a modular monolith because they frequently change together and require local transactions.
- Catalog is extracted into a separate service due to heavy read traffic, caching/search, and distinct scaling needs.
- Payment integrates with external providers and has separate security boundaries, quotas, and operations.
- Notification runs as a dedicated worker/service because its workload is asynchronous and scales with queues.
- The Data Platform handles pipelines and analytics with a lifecycle distinct from transactional applications.

~~~text
                         Clients
                            |
                       API Gateway
                            |
             +--------------+---------------+
             |                              |
             v                              v
     Commerce Application              Catalog Service
     (Modular Monolith)                (Independent)
       |       |       |                       |
       |       |       +--> Support            +--> Catalog DB
       |       +----------> Customer
       +------------------> Order
               |
               +---- API/Event ----> Payment Service
               |
               +---- Event -------> Notification Worker
               |
               +---- Event -------> Data Platform
~~~

In this example, internal modules still maintain crisp boundaries. When a module develops sufficient need for independence, it can be extracted into a service without splitting every other module at the same time.

**Hybrid is not a half-baked state.** It is an intentional choice: keep in-process boundaries where they work well, and introduce distributed boundaries where the benefits of independent deployment outweigh the costs.

## 3. Why Not Extract Every Module into a Microservice?

Every new service adds a unit to build, deploy, monitor, secure, and support. If two capabilities:
- Frequently change together.
- Require synchronous transactions within the same business operation.
- Share the same owner and SLOs.
- Have similar load and resource profiles.
- Lack a clear need for failure isolation.
- Lack a stable contract between them.

keeping them in the same modular monolith can be simpler and more economical.

For example, `Order` and `OrderLine` usually belong to the same aggregate or transaction. Splitting them into two services just because they are two entities could turn every order creation into network calls, sagas, and reconciliation without corresponding organizational benefits.

Conversely, Catalog may face massive read traffic and evolve independently from Order; extracting Catalog permits dedicated caching, search, and scaling without replicating the entire application.

**Choose boundaries based on business capabilities and operational drivers**, not class, table, or controller counts.

## 4. Bounded Contexts and Module Boundaries

A module should represent a slice of the domain with clear language, rules, and responsibilities. Domain-driven design calls this semantic boundary a bounded context.

Examples in e-commerce:
- Catalog manages product descriptions, categories, and attributes.
- Pricing manages prices and promotional policies.
- Order manages order lifecycles.
- Payment manages payment transactions.
- Inventory manages stock reservations and fulfillment stock.
- Customer manages customer profiles.
- Notification manages delivery channels.

Not every bounded context needs a microservice. Contexts can start as modules inside one application, extracting only those requiring runtime independence.

### Signs of a Good Module Boundary

- Has an understandable business name and purpose.
- Has an accountable owner.
- Data is accessed through interfaces owned by the module.
- Other modules do not directly modify internal tables or entities.
- Business rules are enforced inside the owning module.
- Dependency direction is clear with minimal cycles.
- Can be tested without booting every other module.
- Implementations can change without forcing callers to change.

### Signs of Weak Boundaries

- Modules import one another's internal entities/repositories.
- Multiple teams write directly to the same table.
- Changing one field forces recompilation across many modules.
- Business logic is split between module A's controller and module B's repository.
- One use case bounces around multiple modules to complete.
- Modules are named after technical layers (`common`, `utils`, `shared`) without domain ownership.
- Every module depends on a giant shared model.

## 5. Modular Monolith Structure in Spring Boot

A Spring Boot application can organize packages by module:

~~~text
commerce-app/
  src/main/java/com/example/commerce/
    CommerceApplication.java
    order/
      api/
      application/
      domain/
      infrastructure/
    customer/
      api/
      application/
      domain/
      infrastructure/
    support/
      api/
      application/
      domain/
      infrastructure/
    integration/
      catalog/
      payment/
    shared/
      observability/
      security/
  src/test/java/
    order/
    customer/
    support/
~~~

Package structure is the first step. You must define which packages are public, which are internal, and which modules may depend on which.

An Order module interface might look like:

~~~java
package com.example.commerce.order.api;

public interface OrderQueries {
    OrderSummary findSummary(String orderId);
}
~~~

Its implementation sits inside the Order module:

~~~java
package com.example.commerce.order.application;

import com.example.commerce.order.api.OrderQueries;

public class OrderQueryService implements OrderQueries {
    // Inject repositories owned by Order.
}
~~~

Customer or Support calls the published interface rather than directly accessing `OrderRepository` or `OrderEntity`.

This snippet merely illustrates boundaries; a real application requires DTOs, validation, exception handling, and appropriate bean registration.

### Using Spring Modulith Where Appropriate

Spring Modulith provides mechanisms to organize and verify modules inside a Spring Boot app. It can help:
- Define modules by package.
- Verify inter-module dependencies.
- Detect access to internal packages.
- Write module-scoped integration tests.
- Document module relationships via generated diagrams.
- Support application event publication.

Not every modular monolith must use Spring Modulith. You can start with package conventions, ArchUnit, or custom architecture tests. What matters is automated boundary verification rather than relying solely on verbal agreements.

## 6. Controlling Dependencies Between Modules

Desired dependency structure:

~~~text
Web/API Layer
      |
      v
Application Use Cases
      |
      v
Domain Model
      ^
      |
Infrastructure implements ports

Order Module ---> Customer Public API
Order Module ---> Pricing Public API
Order Module ---> Internal Order Repository
~~~

A module should depend only on the public interfaces of other modules. Prevent Order from importing `CustomerEntity` and using it as internal business data.

Mechanisms to apply:
- Java package visibility and module boundaries.
- Gradle subprojects or Maven modules when build isolation is needed.
- ArchUnit tests verifying dependency rules.
- Spring Modulith module verification.
- Dedicated APIs/DTOs per module.
- Code review rules banning internal package imports.

### Should You Create One Gradle Subproject per Module?

Not necessarily. Package/module boundaries may suffice while builds remain fast and modules share one artifact. Subprojects help if you need:
- Independent compilation/testing.
- A clearer dependency graph.
- Separating API artifacts from implementations.
- Better build caching and task isolation.

However, each subproject adds configuration and build complexity. Do not create build modules just so every folder has a `build.gradle`.

## 7. Data Ownership Rules in a Hybrid Architecture

A common tension is that modular monoliths often share a database, whereas microservices own separate databases. Both can coexist if access rules are explicit.

~~~text
Commerce DB
  +-- order tables       (Order module owns)
  +-- customer tables    (Customer module owns)
  +-- support tables     (Support module owns)

Catalog Service
  +-- Catalog DB         (Catalog owns)

Payment Service
  +-- Payment DB         (Payment owns)
~~~

Inside `Commerce DB`, modules may share a database engine/schema or use separate schemas. Yet **each module must have logical ownership over its tables**:
- Only the Order module modifies order tables.
- The Customer module exposes APIs to read/update profiles.
- Support uses published APIs or query interfaces.
- Migrations for one module must never arbitrarily break another module's data.

When a module is extracted, transfer data ownership and access paths. Creating a new database while letting the monolith write directly to both perpetuates coupling.

### Is a Shared Database Always Wrong?

No. A database cluster can serve multiple schemas/modules if:
- Ownership is explicit.
- DB privileges are separated by role/schema where appropriate.
- Migrations are controlled.
- Internal tables of other modules are never queried directly.
- Backup/restore and capacity are managed.
- Extracting a module does not leave behind unmanageable cross-service transactions.

Logical data ownership can precede physical database separation. That is often a more pragmatic migration path.

## 8. Internal Communication vs. Inter-Service Communication

In a modular monolith, modules call public interfaces via in-process function calls. When a capability is extracted into a microservice, communication moves across a network or message broker.

| Scenario | In Modular Monolith | In Hybrid |
| --- | --- | --- |
| Order needs Customer info | Customer public API/interface | HTTP/gRPC or snapshot/event |
| Order needs Payment confirmation | Payment port/adapter | Payment API or command/event |
| Catalog updates products | Internal module event | Integration event from Catalog Service |
| Notification sends email | Application event/job | Queue and Notification Worker |
| Reporting reads data | Published query module | Data product/read model |

Do not keep an identical synchronous interface and swap its implementation to HTTP without considering timeouts, retries, partial failures, and latency. An in-process method call returns immediately; a network call can time out after the server already executed the side effect.

### Ports and Adapters

Order can define a port:

~~~java
public interface PaymentPort {
    PaymentResult authorize(AuthorizePayment command);
}
~~~

Inside the modular monolith, the implementation can adapt to the internal Payment module. Once Payment becomes a separate service, swap in an HTTP/gRPC client implementation. Order use cases still depend on the abstraction, though contracts and semantics must be explicit enough for both implementations to behave equivalently.

Never use abstractions to hide distributed failures. Remote adapters must surface timeouts, retryable errors, idempotency, and pending states accurately in the application model.

## 9. When Synchronous Communication vs. Events?

**Synchronous APIs** fit when the caller needs an immediate answer and business logic cannot proceed without it—such as retrieving a live quote or checking permissions before an action.

**Asynchronous events/commands** fit when work can happen later, producer and consumer lifecycles must be decoupled, or multiple consumers react to one change—such as sending confirmation emails or updating analytics.

In a hybrid architecture:
- Inter-module calls inside the process can use in-process interfaces/events.
- Calls across microservice boundaries require explicit contracts.
- Do not push every internal call onto a broker just for "architectural uniformity".
- Do not chain synchronous calls across multiple services for every step when an asynchronous workflow works better.

### Order Creation Example

~~~text
Client
  |
  v
Commerce App / Order Module
  |
  +--> Customer module: validate reference
  |
  +--> Pricing Service: quote / price snapshot
  |
  +--> Order DB: create order + outbox
                     |
                     v
                  Broker
                     |
            +--------+---------+
            |                  |
            v                  v
      Inventory Service   Notification
            |
            v
      reservation result
            |
            v
      Order state update
~~~

Real designs must specify which steps are sync vs. async, when an order is considered accepted vs. confirmed, retry strategies, and compensation if reservation or payment fails.

## 10. Transactions Within Modules vs. Across Microservices

In a modular monolith, multiple modules can participate in a single database transaction when the domain and schema permit. For instance, `Order` and `OrderLine` commit atomically inside the Order boundary.

When a module splits into a service, that transaction can turn into a distributed workflow requiring:
- Saga orchestration/choreography.
- Transactional outboxes.
- Idempotent command/event consumers.
- Reservations and compensation.
- State machines for intermediate states.
- Reconciliation when a step's outcome is unclear.

Avoid extracting a module tightly entangled in dense cross-module transactions before figuring out how to partition business invariants cleanly.

### Transaction Boundaries Signal Service Boundaries

Observe which data must always update atomically. If an operation routinely writes Order, Payment, and Inventory in a single transaction, splitting all three can raise costs sharply. Keep tightly coupled invariants in one module, or design an asynchronous workflow if the business allows intermediate states.

Not every cross-module transaction forbids splitting; evaluate frequency, invariant sensitivity, and tolerance for eventual consistency.

## 11. Consistency in a Hybrid Architecture

A modular monolith can read within the same transaction and generally offers stronger consistency among modules sharing a DB. Microservices with dedicated datastores must often tolerate replication lag or eventual consistency for certain read models.

For example, Catalog Service emits `ProductUpdated`; Commerce App consumes the event and updates a support-screen projection. Until the event is processed, the projection may be stale.

Define:
- The authoritative source for each field.
- Read-after-write requirements.
- Projection freshness SLAs.
- Duplicate/out-of-order handling.
- Rebuild/replay mechanisms.
- Which business decisions must consult the authoritative source.

Never rely on an eventually consistent projection to decide sensitive transactions if staleness exceeds business tolerance.

### Business Snapshots

Order can store the product name and unit price at the time of purchase. This is an intentional snapshot preserving transaction history, not a replica that must stay in sync with Catalog. Contracts must distinguish snapshot data from live reference data.

## 12. Strategy for Extracting a Module into a Microservice

A module in a modular monolith does not automatically become a microservice simply by moving its package to another repository. Address step by step:
1. Ownership and domain boundaries.
2. Public interfaces and contracts.
3. Database ownership.
4. Synchronous/asynchronous communication.
5. Data migration and cutover.
6. Dedicated build/test/deploy pipelines.
7. Observability, security, capacity, and on-call.
8. Rollback and retiring the old path.

### Strangler Pattern

The strangler pattern incrementally shifts traffic or capabilities from the monolith to the new service:

~~~text
Before:
  Client ---> Monolith
                 |
                 +--> Catalog logic

Transition:
  Client ---> Monolith -----> Catalog Service
                 |
                 +--> Other modules

After:
  Client ---> Gateway ---> Catalog Service
                         -> Commerce App
~~~

Initially, the monolith can act as a facade or adapter, forwarding selected requests to the new service. Once all callers migrate, the old logic is removed.

The benefit is migrating in small slices while keeping the system live. The cost is maintaining temporary bridges, dual-reads/dual-writes, or routing logic; set deadlines and removal criteria so transition layers do not become permanent.

## 13. Branch by Abstraction

When existing code calls an internal implementation directly, introduce an abstraction before relocating deployment.

~~~text
Before:
  OrderUseCase ---> CatalogRepository

Step 1:
  OrderUseCase ---> CatalogPort
                         ^
                         |
                  LocalCatalogAdapter

Step 2:
  OrderUseCase ---> CatalogPort
                         ^
                         |
                  RemoteCatalogAdapter

Step 3:
  Remove local implementation after cutover
~~~

Steps:
1. Place an interface at the boundary owned by the caller.
2. Switch callers to the interface, keeping existing behavior.
3. Build the remote implementation and verify contracts.
4. Shift traffic via configuration/feature flags as needed.
5. Reconcile results and monitor latency/errors.
6. Delete the old implementation once no consumers remain.

This reduces risk because most structural refactoring happens before crossing a network boundary.

## 14. Migrating Data from Monolith to New Service

Suppose Catalog data resides in `Commerce DB` and must move to `Catalog DB`.

Illustrative path:
1. Inventory tables, owners, foreign keys, and all direct queries.
2. Create the new schema in Catalog Service.
3. Backfill existing data with checkpoints and row-count/business-hash verification.
4. Set up CDC/outbox or synchronization for changes occurring during backfill.
5. Shift a portion of read traffic to the new service.
6. Compare old vs. new outputs and measure latency.
7. Transfer write ownership to Catalog.
8. Stop writes to old tables once callers have migrated.
9. Remove old read/write paths after completion gates are met.

### Dual-Write Risks Inconsistency

If the monolith writes to the old DB and then calls the Catalog API to write to the new DB, one can succeed while the other fails. There is no automatic atomic transaction spanning both systems.

Use outboxes, CDC, or a single source of truth during transition. If dual-writing is unavoidable, establish explicit idempotency, reconciliation, and conflict handling. Avoid leaving two sources of truth permanently.

### Backfill and Event Ordering

During backfill, a newer `ProductUpdated` event may arrive before or after an older snapshot. Use reliable versions, timestamps, or sequences so stale data never overwrites newer data. Also handle records deleted during backfill and tombstones.

## 15. Expand–Migrate–Contract for Schemas and APIs

Breaking changes should be phased:

**Expand**
- Add new tables/columns/APIs/events.
- Keep existing structures working.
- Deploy producer bridges and verify compatibility.

**Migrate**
- Backfill data.
- Switch consumers to new interfaces.
- Dual-read or adapt as planned.
- Monitor traffic, errors, and reconciliation.

**Contract**
- Confirm no valid consumers still use the old path.
- Stop old writes/reads.
- Drop obsolete columns, endpoints, packages, or adapters.
- Update catalogs, docs, and runbooks.

Never drop a database column in the same first release that adds a new column while older pods are still running. Never remove a monolith endpoint before mobile apps, partners, and workers have migrated.

## 16. Hybrid Architecture in a Monorepo

A monorepo can house the modular monolith alongside microservices:

~~~text
platform/
  commerce-app/
    build.gradle
    src/main/java/
      order/
      customer/
      support/
  catalog-service/
    build.gradle
    src/main/java/
  payment-service/
    build.gradle
    src/main/java/
  notification-worker/
    build.gradle
    src/main/java/
  contracts/
    openapi/
    events/
  build-logic/
~~~

Each can build separately:

~~~bash
./gradlew :commerce-app:test
./gradlew :catalog-service:bootJar
./gradlew :payment-service:check
~~~

If services depend on contract artifacts in the same repository, the task graph builds only the required contracts. Building Catalog should not automatically compile all of Commerce App.

A monorepo simplifies cross-boundary changes in a single pull request, though it requires:
- Path/dependency-aware CI.
- Directory/module ownership.
- `CODEOWNERS` or tailored review policies.
- Explicit artifact/contract versioning.
- Tested build conventions.
- Rules barring imports of implementation modules across boundaries.

## 17. Hybrid Architecture in Multi-Repo

An alternative layout:
- Commerce modular monolith in one repo.
- Catalog Service in its own repo.
- Payment Service in its own repo.
- Notification Worker in its own repo.
- Contracts/schemas in a versioned registry or dedicated repository.

Benefits include clear ownership and pipelines with independent release cadences. Costs include multi-repo pull requests for cross-cutting changes, publishing dependency artifacts, and consumers tracking compatibility.

You can use a dedicated contracts repository or publish OpenAPI/Protobuf/JSON Schema artifacts from producers. Avoid sharing implementation source across services solely to share DTOs.

## 18. CI/CD and Releases in a Hybrid Architecture

Each deployable unit should have an appropriate pipeline:
- Modular monolith builds/tests/packages one artifact.
- Catalog service builds/deploys independently.
- Payment service enforces appropriate release/security gates.
- Workers run dedicated message and consumer-contract tests.
- Contract changes trigger verification for affected consumers.

Sample pipeline:

~~~text
Change detected
      |
      v
Identify affected modules/services
      |
      v
Compile + unit tests for affected build
      |
      v
Architecture + contract checks
      |
      v
Integration tests for changed boundary
      |
      v
Package immutable artifact/image
      |
      v
Scan + publish
      |
      v
Deploy selected unit
      |
      v
Canary + SLO verification
~~~

If a change only touches Catalog, Payment does not need building or deploying. Yet if Catalog's contract changes, consumer verification for Order/Commerce must run per the impact graph.

### Independent Builds Do Not Eliminate System Testing

Some end-to-end tests are still required for checkout, payment, inventory, and critical journeys. The goal is avoiding running every service in every PR test; scope tests by dependency and risk.

## 19. API Gateway and Routing During Transition

When extracting a capability, a gateway can route certain endpoints to the new service while keeping others on the monolith:

~~~text
/api/catalog/**  ---> Catalog Service
/api/orders/**   ---> Commerce App
/api/customers/** ---> Commerce App
~~~

The gateway must manage:
- Authentication/authorization and tenant context.
- Rate limits and quotas.
- Routing/versioning.
- Request/response headers.
- Correlation IDs and trace propagation.
- Timeouts and bounded retries.
- Canary/traffic splitting where applicable.

Do not place complex business logic in the gateway merely to avoid updating consumers. The gateway is a routing/policy layer; domain logic belongs in the owning service.

During transitions, prevent two routes from writing to the same data source without clear ownership. Routing must enforce a single authoritative writer per capability.

## 20. Security Boundaries in a Hybrid Model

Modules in the same process can share in-app identity/context, while microservices enforce separate network boundaries. When splitting:
- Service-to-service authentication must be explicit.
- User/tenant authorization must propagate securely.
- Never trust client-supplied headers unless validated/overwritten by the gateway.
- Secrets/certificates require lifecycles and rotation.
- Network policies restrict callers.
- API/event payloads are classified and minimized.
- Access auditing and data retention are enforced.
- Do not share database credentials across services when isolation is needed.

An extracted service can provide a stronger security boundary, but only when identity, authorization, networking, and secrets are configured properly. Splitting processes while sharing the same DB admin privileges provides minimal isolation.

## 21. Observability and Operations Across Boundaries

A request may flow from the monolith to Catalog, Payment, and Notification. Unified correlation/trace context is required for debugging.

Monitor:
- Latency and error rates per module/service.
- Request volume and fan-out.
- Dependency timeouts/retries/circuit breakers.
- Queue lag and event processing age.
- DB connections, locks, and query latency.
- Resource usage and autoscaling.
- Contract mismatches and schema decode failures.
- Business outcomes such as checkout success and payment completion.

In a modular monolith, per-module metrics reveal which module drives load or errors within the shared process. In microservices, service-level metrics and distributed tracing isolate network and dependency issues.

Do not monitor only CPU and memory. A Payment Service with low CPU that is hitting provider rate limits can still bottleneck checkout.

## 22. SLOs and Failure Isolation

A hybrid architecture needs SLOs at both service and user-journey levels:
- Catalog p95 latency under threshold.
- Payment success/error rates aligned with provider behavior.
- Checkout completion rate.
- Notification delivery age.
- Data projection freshness.

When Catalog is down, Order may use price/metadata snapshots if business rules permit; when Payment is down, checkout may stay pending; when Notification is down, orders can still be created and alerts sent later. Fallbacks must obey domain semantics rather than returning generic default responses.

### Distinct Failure Modes

- Modules in the same process share blast radius from JVM crashes, memory pressure, or thread pool exhaustion.
- Microservices fail independently, yet can trigger timeouts and retry storms at callers.
- Shared databases/caches/brokers remain shared points of failure.
- Gateways can become bottlenecks.
- A bug in one module can exhaust a shared thread pool and starve others.

Splitting services improves isolation only when paired with proper resource boundaries, timeouts, concurrency limits, fallbacks, and dependency topologies.

## 23. Scaling on Demand

A key hybrid benefit is scaling only the capabilities that need it.

Examples:
- Catalog Service scales from 3 to 15 replicas during flash sales.
- Commerce App stays at 5 replicas because Order/Customer traffic is lower.
- Notification Worker scales based on queue lag.
- Payment Adapter is bounded by provider quotas, using rate limiting rather than scaling pods indefinitely.

However, if Commerce App still holds Catalog logic or every Order request synchronously calls Catalog multiple times, load stays coupled. After extraction, remove legacy logic and optimize fan-out/caching.

### Independent Scaling Requires Dependency Capacity

Scaling Catalog to 15 pods helps little if Catalog's database caps at 500 connections or the Search cluster is saturated. Account for total connection pools, DB IOPS, caches, brokers, and provider quotas.

## 24. Costs and Trade-offs of a Hybrid Architecture

| Item | Benefits | Costs / Risks |
| --- | --- | --- |
| Modular monolith core | Simpler transactions and code flows | Single artifact, shared process blast radius |
| Selective microservices | Independent scaling/deployment/ownership | Networking, data consistency, on-call |
| Shared platform | Standardized builds, observability, security | Platform costs and shared dependencies |
| API/event contracts | Clear boundaries and consumer autonomy | Versioning, compatibility, and migrations |
| Data replication | Read models tailored per workload | Lag, replay, reconciliation |
| Selective extraction | Avoids big-bang rewrite risk | Temporary bridges and dual-run phases |
| Monorepo | Easier cross-boundary changes | CI and ownership governance required |
| Multi-repo | Crisp pipelines/releases | Coordination and dependency artifacts |

TCO must include:
- Baseline runtime footprint per process.
- CI/CD, artifact registries, and image scanning.
- Databases, brokers, caches, and storage.
- Logs, metrics, traces, and alerts.
- Security, secrets, certificates, and audits.
- Multi-version testing.
- Team coordination, on-call, and incident response.
- Migrations, dual-runs, and retiring legacy paths.

A hybrid architecture is not inherently cheaper. It lets you intentionally choose where to pay distributed systems costs and where to keep things simple.

## 25. When to Keep a Capability in the Modular Monolith

Keeping a module internal is usually sensible when:
- Business rules change together.
- Many transactions require local atomicity.
- Load and SLOs resemble other modules.
- Separate failure or security boundaries are unnecessary.
- The same team owns and operates it.
- Inter-module communication is very frequent and synchronous.
- Costs of splitting data/APIs outweigh benefits.
- The domain is still unstable and boundaries are evolving.

For instance, `Order` and `OrderLine` usually belong together; `Customer` and `Support` can live in one application as separate modules if ownership and data boundaries are clear. Decisions follow business reality—there is no universal list of modules that must always be split.

## 26. When to Extract into a Microservice

Extract when evidence supports one or more drivers:
- A capability needs to deploy frequently on its own cadence.
- Workloads have starkly different scaling profiles.
- Separate failure isolation or security boundaries are needed.
- Data ownership is clear and separable from shared DBs.
- A team can own it from code to production.
- Consumer contracts are stable and testable.
- Infrastructure, observability, and on-call practices are mature enough.
- The new consistency model and workflows are acceptable.
- Measurable benefits outweigh migration and operational overhead.

Do not split merely because a module has many classes, many tables, or wants a different technology stack. A large module may just need internal refactoring before justifying separate deployment.

## 27. Boundary Selection Example: Commerce

Suppose a system has:
- Catalog: 70% read traffic, heavy caching/search, infrequent updates.
- Order: transactional business rules, heavy invariants, explicit transaction needs.
- Payment: external provider integration, distinct quotas and security.
- Notification: asynchronous tasks, retries, and queues.
- Support: internal UI, evolving alongside Order/Customer.

A hybrid option:
- Extract Catalog into a microservice.
- Extract Payment once ownership and quota management are clear.
- Extract Notification Worker because queue workloads are independent.
- Keep Order, Customer, and Support inside the modular monolith if they evolve and transact together.
- Define contracts for Catalog, Payment, and Notification.
- Preserve internal module boundaries so further extraction remains straightforward if evidence emerges.

This is an illustrative choice. If Order and Customer develop independent release cadences or need security isolation, boundaries may shift. If Catalog and Order strictly require strong shared transactions on the same data, extracting Catalog may not fit as shown.

## 28. Evolution Roadmap from Monolith to Hybrid

A practical roadmap may consist of:

**Phase 1 — Clarify Structure**
- Build a domain map and dependency graph.
- Assign module owners.
- Partition packages by capability.
- Block access to internal packages/databases.
- Add architecture tests.

**Phase 2 — Strengthen Builds and Testing**
- Per-module builds/tests.
- Dependency impact analysis in CI.
- Contract and integration tests at boundaries.
- Per-module/use-case observability.
- Standardized configuration and releases.

**Phase 3 — Select Capabilities to Extract**
- Base choices on release waits, scaling, failures, and data ownership.
- Define API/event contracts.
- Design migrations, data ownership, and rollback.
- Stand up the new service with its own pipeline and owner.

**Phase 4 — Shift Traffic and Data**
- Backfill and set up CDC/outbox as needed.
- Apply branch by abstraction/strangler routing.
- Canary and reconcile.
- Transfer write ownership.
- Retire old paths once gates pass.

**Phase 5 — Measure and Adjust**
- Compare SLOs, lead time, deployment autonomy, and TCO.
- Review incidents, on-call load, and dependency waits.
- Hold steady, extract more, or re-consolidate based on data.

There is no requirement to promise every module will eventually become a microservice. A system can thrive in a stable hybrid architecture for years.

## 29. Rollback and Transitional States

During extraction, things can go wrong:
- The new service fails after traffic shifts.
- Backfill misses records.
- Events arrive duplicated or out of order.
- Monolith and new service writes diverge.
- Legacy consumers break compatibility.
- The new database lacks capacity.

Rollback plans must answer:
1. Who is the authoritative data source in each phase?
2. How long can traffic be routed back to the monolith?
3. Must writes made in the new service be synced back?
4. How can already-published events be replayed?
5. At what point is rollback impossible because schemas/data diverged?
6. When is forward-fixing preferable to rolling back?
7. Do reconciliation and idempotency prevent duplicate transactions?

Never design rollback solely as flipping a gateway URL if writes have already occurred independently in two places.

## 30. Architecture Fitness Functions

Certain architectural properties can be verified automatically:
- Modules do not import internal packages of other modules.
- Only the owning module accesses its repositories/tables.
- No cyclic dependencies among modules.
- Each microservice has dedicated build/test tasks.
- API/event schemas undergo compatibility checks.
- No shared persistence entities across services.
- Services include mandatory health checks, metrics, and trace context.
- Supported consumer contracts pass.
- Coordinated deployment rates are tracked.
- Zero uninventoried direct DB dependencies remain.

These checks are **fitness functions**: automated rules preventing architectural decay as code changes. They do not replace domain reviews; a module can pass package rules while still having flawed business boundaries.

### ArchUnit Example

~~~java
@AnalyzeClasses(packages = "com.example.commerce")
class ModuleBoundaryTest {

    @ArchTest
    static final ArchRule order_must_not_access_customer_internal =
        noClasses()
            .that().resideInAPackage("..order..")
            .should().dependOnClassesThat()
            .resideInAPackage("..customer.infrastructure..");
}
~~~

This snippet illustrates one architectural rule; configure the ArchUnit dependency and your application's actual packages. Add rules for other modules or use Spring Modulith to verify module dependencies.

## 31. Anti-Patterns in Hybrid Architecture

**Modulith in package naming only:** modules still directly read/write each other's tables/entities. Enforce public APIs, dependency rules, and architecture tests.

**Distributed monolith:** multiple services that must deploy together, share a database, and make tightly coupled synchronous calls. Reduce coupling and establish ownership.

**Ownerless shared database:** every service writes to the same tables with no migration control. Enforce module/service ownership and role/schema policies.

**Splitting one transaction into many network calls:** raises latency and introduces intermediate states the business rejects. Keep appropriate transaction boundaries or design intentional sagas.

**Keeping two long-term sources of truth:** monolith and service both write to the same data without reconciliation. Establish one authoritative writer and a cutover plan.

**Gateway holding domain logic:** the routing layer turns into a new monolith. Move business rules back to owning services.

**Giant common module:** every module depends on shared DTOs/entities/domain models. Extract small, versioned contracts/libraries.

**Splitting by entity/table:** every table becomes a service, forcing business flows across many network hops. Partition by business capability/aggregate.

**Extracting without on-call ownership:** services have separate pipelines with nobody operating them. Owners must carry production responsibility.

**Skipping compatibility windows:** producer and consumer deploy out of sync and break at runtime. Use expand–migrate–contract.

**Unreconciled dual-writes:** two DBs silently drift apart. Enforce single sources of truth, outbox/CDC, and reconciliation.

**Never cleaning up transition adapters:** strangler proxies and compatibility shims linger forever, adding complexity. Assign owners, metrics, and sunset criteria.

**Scaling services while forgetting dependencies:** adding replicas overwhelms DBs, caches, or providers. Plan capacity end-to-end.

**Measuring success by microservice count:** deployable count rises while lead time and TCO fail to improve. Measure real outcomes and autonomy.

## 32. Hybrid Architecture Design Checklist

- [ ] Domains/bounded contexts are identified with clear owners.
- [ ] Module boundaries in the modular monolith have public APIs and dependency rules.
- [ ] Modules do not access each other's internal persistence.
- [ ] Extracted services have explicit deployment/scaling/failure/security drivers.
- [ ] Each microservice owns its data and migrations.
- [ ] Shared DBs enforce ownership, permissions, and migration policies.
- [ ] API/event contracts specify schemas, semantics, versions, and consumer inventories.
- [ ] Sync/async communication aligns with business requirements.
- [ ] Transaction boundaries and eventual consistency are defined.
- [ ] Outboxes, idempotency, retries, and reconciliation have clear owners.
- [ ] Migrations define backfill, cutover, rollback, and cleanup paths.
- [ ] Build/test/deploy pipelines run per deployable unit.
- [ ] Contract tests cover supported consumers.
- [ ] Cross-boundary observability has correlation and ownership.
- [ ] Security identities, secrets, tenant scopes, and data retention are managed.
- [ ] Capacity and SLOs of shared dependencies are accounted for.
- [ ] On-call rotations and runbooks exist for every service.
- [ ] TCO includes platform, network, data, and coordination overhead.
- [ ] Pre/post-migration metrics and stop criteria are defined.
- [ ] No mandate to extract every module without proven benefit.

## 33. Practice Exercise

An e-commerce platform is currently a Spring Boot monolith containing modules for Catalog, Order, Customer, Payment, Notification, and Support. Catalog handles most read traffic; Payment integrates with external providers; Notification processes emails/SMS via queues; Order and Customer frequently share transactions; Support is primarily read-only.

Propose a hybrid architecture and explain:

1. Which modules belong in the modular monolith, and which can be extracted as microservices? State what evidence to gather beforehand.
2. Runtime diagram and data ownership after extraction.
3. Public interfaces and dependency rules among internal modules.
4. API/event contracts across Commerce App, Catalog, Payment, and Notification.
5. Order transaction boundaries and how Payment/Inventory are handled if applicable.
6. Roadmap to migrate Catalog data from the monolith database to Catalog DB.
7. How to use outbox/CDC, backfill, dual-reads, and reconciliation.
8. Independent CI/build/deploy per deployable unit in a monorepo or multi-repo.
9. Required observability, SLOs, security, and capacity planning.
10. Rollback when Catalog Service has accepted writes while Commerce App still runs an older version.
11. Fitness functions protecting module boundaries.
12. Metrics and TCO to decide whether to extract Payment next or keep it inside the application.

Present two options: one favoring the modular monolith and one extracting more services. Compare benefits, costs, and risks of each, then make a selection under clearly stated assumptions.

## Conclusion

Modular monoliths and microservices can coexist intentionally in a single architecture. A modular monolith keeps capabilities that share tight transactions, change rates, and ownership inside one application while preserving crisp module boundaries. Microservices are reserved for capabilities with proven needs for independent deployment, scaling, isolation, or ownership.

A sustainable hybrid roadmap starts with domain/module boundaries, then extracts selectively via contracts, data ownership, backfills, outboxes, cutovers, and reconciliation. Builds, tests, deployments, security, and observability must align with the new boundaries, while remaining internal modules stay protected by architecture tests. Success is measured by change velocity, SLOs, costs, and real team autonomy—not by the number of microservices created.
