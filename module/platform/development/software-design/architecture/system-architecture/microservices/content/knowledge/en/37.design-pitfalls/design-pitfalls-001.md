# Distributed Monolith and Synchronized Multi-Service Releases

A system with multiple deployments, multiple repositories, and multiple databases has not necessarily achieved an independent microservices architecture. If changing a small API requires modifying and releasing five services simultaneously; if services call one another in long chains, write to the same database, or depend tightly on internal schemas; if one service cannot be deployed or rolled back until another service is upgraded, the system may have become a **Distributed Monolith**.

A Distributed Monolith has a distributed deployment topology but retains the strong coupling of a monolithic application. Components run in separate processes or containers, yet business changes, runtime failures, and release workflows still propagate across multiple services. The organization pays the network, operational, and debugging costs of a distributed system without receiving the corresponding deployment autonomy.

**Synchronized multi-service releases** are often a symptom of this problem. When a change is only safe if multiple services upgrade together within a single window, either the contract between them is not compatible enough or the business boundaries have not been partitioned properly.

This lesson explains how to identify a distributed monolith, distinguish it from a modular monolith and a microservices system with reasonable release coordination, find the root causes of coupling, assess the impact, and then untangle it step by step using domain boundaries, data ownership, contract compatibility, expand-contract, event-driven integration, and independent rollouts.

## 1. What is a Distributed Monolith?

A **Distributed Monolith** is an architecture with multiple separately deployable components that are so tightly coupled they must be changed, tested, operated, or released as one large unit.

Example:

    Checkout Service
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
    Payment Service

Every request must traverse multiple services synchronously. One service renaming a field or changing a response can force other services to change in the same release. If one link is slow, the entire checkout slows down. If one dependency fails a deployment, multiple capabilities fail together.

Another example is multiple services that have separate databases in name only, while in practice reading from and writing to tables in a shared database. Each team deploys its service independently, yet a schema migration requires coordinating multiple teams. Data ownership remains centralized and ambiguous.

A Distributed Monolith is not defined by the number of services, the number of repositories, or the use of Kubernetes. It is identified by **the degree of coupling during change and operations**.

## 2. How Do a Modular Monolith and Microservices Differ?

It is necessary to distinguish three architectural styles:

| Characteristic | Modular Monolith | Autonomous Microservices | Distributed Monolith |
| --- | --- | --- | --- |
| Runtime | One application/process or a deliberate few runtimes | Multiple independent services | Multiple services/processes |
| Code boundaries | Clear modules, controlled dependencies | Services with domain boundaries | Modules/services with cross-boundary dependencies |
| Data | May share a DB, but with clear module ownership | Each service owns its own data | Multiple services modify shared schemas/tables |
| Communication | In-process module calls | Contract-based APIs/events | Dense RPC chains or shared implementation |
| Release | Single artifact/release batch | Can release independently based on compatibility | Typically requires a synchronized release train |
| Runtime failures | Mostly in-process errors | Isolatable per service | Failure in one service easily spreads system-wide |
| Operations | Few distributed components | Many components, but with autonomy | Many components and high coordination cost |
| Scaling | By application or deliberately split modules | By workload/service | Often must scale the whole chain or still bottleneck on a shared dependency |

**A Modular Monolith is not a failed architecture.** If the domain is not yet stable, the team is small, or transactions require strong consistency, a monolithic application with well-enforced module boundaries can be simpler and more effective than distributing prematurely.

**Microservices do not mean services can never be deployed together.** Some cross-service changes may require a coordinated rollout, but contracts and processes should allow compatible versions to coexist for a period of time. Frequent synchronized releases for minor changes are a signal worth investigating.

## 3. Warning Signs

Common symptoms include:

1. A field change in service A forces B, C, and D to modify code at the same time.
2. One service's release pipeline always waits for other services to finish deploying.
3. A single service cannot be rolled back independently because the old version is incompatible with the remaining services.
4. A single business request must synchronously call through many services before returning a response.
5. Services directly query one another's databases or schemas.
6. Multiple services share an internal entity/library that introduces breaking changes.
7. A service cannot run integration tests without starting nearly the entire system.
8. When one dependency fails, a cascade of services time out or exhaust threads/connections.
9. Teams do not know who owns a given table, event, or business rule.
10. A schema change forces all services to upgrade at the exact same time.
11. Services share the same release cycle solely due to internal dependencies rather than business needs.
12. A minor bug fix requires coordinating multiple teams and multiple deployment windows.
13. Two versions of an API/provider cannot run concurrently during a rollout.
14. A service only makes sense when run alongside a locked-version set of other services.

No single symptom by itself proves a distributed monolith. For example, a major protocol upgrade may require planned coordination. You need to look at frequency, severity, rationale, and the ability to deploy independently for routine changes.

## 4. Why Does a Distributed Monolith Form?

### 4.1. Splitting services by technical layer instead of business capability

For example, splitting into:

- User CRUD Service.
- Database Access Service.
- Validation Service.
- Notification Utility Service.
- Common Business Service.

A simple use case must call multiple small services. These services do not own a complete capability; they merely scatter the steps of a single business operation.

A good boundary usually revolves around a capability/bounded context such as Order, Billing, Inventory, or Customer Profile. It has its own data, rules, and contracts clear enough to evolve.

### 4.2. Shared database and shared schema

If Order Service and Billing Service both modify the `orders` table, both depend on each other's columns, indexes, constraints, and transactions. The database can become an implicit integration interface.

One team altering a column or constraint will affect the other service. Even though the processes are separate, data ownership has not been separated.

### 4.3. Overly long synchronous call chains

An API may call 5–8 services sequentially. Each hop adds latency, timeouts, and failure modes. Services become unable to serve functionality when a non-essential dependency fails.

If each service also retries, total request volume and wait time can surge dramatically.

### 4.4. Contracts without compatibility

A provider changes a field, enum, or semantics immediately upon deployment. Old consumers cannot read the new response. Teams are forced to release the provider and all consumers at the same time.

### 4.5. Shared libraries containing domain logic

A common library containing JPA entities, business rules, DTOs, and repositories is imported by many services. Changing a single class or field forces a rebuild/redeploy of all consumers.

A shared library for logging, tracing, authentication clients, or stable utilities can be useful. The problem lies in using a library to share **frequently changing data models and business rules** across services.

### 4.6. Distributed transactions and lockstep workflows

Services need an atomic transaction together but lack clear aggregate boundaries. Teams use a transaction coordinator or sequential calls and then attempt manual rollbacks. As a result, services remain tightly coupled to the same workflow.

### 4.7. A single repository without clear boundaries

A monorepo by itself does not create a distributed monolith. However, if every service builds from a shared source model, release versions are locked, and changing any module requires building everything, the monorepo can expose existing coupling.

Conversely, multiple repositories do not guarantee autonomy either if APIs and databases are tightly coupled.

## 5. Coupling Has Multiple Layers

To fix the right root cause, coupling must be categorized:

| Layer | Example | Symptom |
| --- | --- | --- |
| Domain coupling | Service B depends on A's internal rules | Changing A's business rule forces B to change |
| Data coupling | Modifying shared tables or reading internal schemas | DB migrations require releasing multiple services |
| Contract coupling | Breaking payload/API changes | Consumers must upgrade simultaneously |
| Temporal coupling | A only works while B is online | Dependency outage brings down A |
| Deployment coupling | Artifacts must be released together | Cannot roll out or roll back independently |
| Operational coupling | Sharing pools, queues, or quotas | One service exhausts another service's resources |
| Organizational coupling | Multiple teams jointly own one capability | Changes require continuous coordination |
| Security coupling | Sharing credentials or broad DB privileges | Difficult to limit blast radius |

An architecture may have separated its databases yet remain coupled at the domain and deployment layers. You must address the layers that directly impact autonomy goals, not just change topology.

## 6. Example: Synchronized Release Due to a Response Change

Suppose Customer Service v1 returns:

    {
      "id": "c-123",
      "name": "An"
    }

Order Service reads the `name` field. Later, Customer Service wants to rename it to `displayName` and remove `name`:

    {
      "id": "c-123",
      "displayName": "An"
    }

If the provider deploys the new version immediately, the old Order Service may receive `null` or fail deserialization. The team is forced to:

1. Modify Order Service.
2. Rebuild.
3. Deploy Customer Service and Order Service in the same window.
4. Coordinate a rollback if either one fails.

This is contract coupling.

A more compatible transition:

**Step 1:** Customer Service adds `displayName` while keeping `name`.

    {
      "id": "c-123",
      "name": "An",
      "displayName": "An"
    }

**Step 2:** Deploy the backward-compatible provider first.

**Step 3:** Order Service switches to `displayName` and is released independently.

**Step 4:** Monitor usage and confirm no consumers are still reading `name`.

**Step 5:** Mark `name` as deprecated, and remove it only after the compatibility window ends.

Thanks to expand-contract, provider v2 and consumer v1 can temporarily run side by side.

## 7. Shared Databases Are a Common Source of Coupling

Example:

    Order Service --------+
                         |
    Billing Service -----+----> shared_db
                         |        orders
    Support Service -----+        customers
                                  payments

If every service has direct SELECT/UPDATE privileges on the tables, there is no clear owner. One team can mutate data without going through the validation of the service that owns the business capability.

Steps to remove coupling:

1. Identify the owner for each table/aggregate.
2. Inventory all readers and writers, including batch jobs, BI, and operational scripts.
3. Route writes through the owner's API/commands.
4. For heavy read queries, build projections or read models with explicit contracts.
5. Use outbox/CDC to synchronize necessary data.
6. Revoke consumers' direct access after verification.
7. Separate physical databases only when the benefits in ownership, scaling, security, or operations are large enough.

**Database-per-service is about logical ownership before it is about the number of database servers.** You can start with separate schemas/roles within the same cluster, provided consumers cannot directly modify the owner's data.

## 8. Synchronous Call Chains and Temporal Coupling

Checkout example:

    Gateway
      -> Order
          -> Customer
              -> Pricing
                  -> Inventory
                      -> Payment
                          -> Notification

If Notification fails, should checkout fail? If Pricing is slow, how long does Order hold a worker? If Inventory times out after a reservation succeeds, does Order know the outcome?

Classify dependencies by necessity:

- **Critical synchronous:** must have an answer before confirming the transaction, e.g., checking a reservation per contract.
- **Non-critical synchronous:** can be skipped or served via projection/cache if policy allows.
- **Asynchronous side effect:** emails, analytics, or reports can usually be processed after the business event commits.
- **Read model:** can be updated eventually from events.

Reduce the number of hops on the critical path. Move work that can happen later to durable events or jobs. However, do not turn a command that requires confirmation into a fire-and-forget event if the caller must know the result before committing the business operation.

### 8.1. Timeouts do not eliminate temporal coupling

If Order calls Customer with a 2-second timeout, Order still depends on Customer during those two seconds. When Customer fails, thousands of requests can hold threads and connections.

You need an overall deadline, bulkheads, circuit breakers, and business-appropriate fallbacks. But these mechanisms reduce blast radius—they do not fix domain boundaries on their own.

## 9. Shared Libraries and Shared Data Models

A common library like the following can cause lockstep coupling:

    common-domain
      CustomerEntity
      OrderEntity
      PaymentEntity
      CustomerRepository
      BusinessValidationRules
      SharedStatusEnum

Every service imports the same models. Changing a single field or annotation can force re-releasing everything.

Share selectively:

**Usually safe to share:** logging/tracing conventions, stable protocol utilities, versioned security primitives, API clients generated from contracts.

**Requires careful consideration:** business DTOs, ORM entities, repositories, frequently changing enums, business rules, and database migrations.

A consumer service should have its own model tailored to its use case. For example, Order needing a customer display snapshot can define an `OrderCustomerSnapshot` DTO rather than importing `CustomerEntity` from Profile.

**Code reuse does not mean shared ownership.** You can use schemas/IDLs to generate clients without sharing implementations or database entities.

## 10. Deployment Coupling: Inability to Release Independently

Common causes include:

- Breaking changes in provider APIs.
- Consumers requiring new fields immediately.
- Database migrations dropping fields before consumers migrate.
- Multiple services sharing the same artifact/version.
- Configs or secrets changing simultaneously without a compatibility window.
- New event schemas unreadable by old consumers.
- Release pipelines forced to wait on a group of services for no technical reason.
- Smoke tests that only run when the entire stack is deployed together.

An independent pipeline needs:

- Separate artifact build and test.
- Contract tests with providers/consumers.
- Compatibility checks.
- Canary or rolling deployments.
- Health and business checks.
- Per-service rollback.
- Observability to detect consumer errors when a provider changes.

But splitting pipelines solves only part of the problem. If APIs and data remain breaking, separate pipelines only make incidents harder to coordinate.

## 11. Distinguishing Legitimate Coordinated Releases from Anti-Patterns

Some changes genuinely require coordination, for example:

- A new protocol that cannot run alongside the old protocol.
- A distributed algorithm requiring an epoch/consensus change via a migration procedure.
- A redesigned cross-service invariant requiring a workflow cutover.
- A security vulnerability forcing urgent revocation of an old contract on a strict deadline.

However, these cases should be planned exceptions.

| Scenario | Is a synchronized release justified? | Recommended approach |
| --- | --- | --- |
| Adding an optional field to a response | Usually no | Provider adds first; consumer upgrades later |
| Renaming a field and removing the old one | May need a window, but avoid big bang | Expand-contract |
| Changing a provider's internal business rule | Usually no | Keep contract and semantics stable |
| Making a breaking event schema change | May require migration | Version events, compatible consumers, replay |
| Transferring data ownership | Has a coordinated cutover | Backfill, delta, fencing, and reconciliation |
| Urgent security protocol change | May require coordination | Roll out with clear policy and deadline |
| Splitting an aggregate with atomic invariants | May require major redesign | Re-evaluate domain boundaries |

The goal is not to ban all coordinated releases. The goal is to eliminate unnecessary synchronized releases and make truly necessary coordination explicit.

## 12. Impact on Reliability and Performance

A distributed monolith can suffer both kinds of costs:

**Distributed costs:** network latency, serialization, connection pools, DNS, retries, brokers, deployments, monitoring, and incident coordination.

**Monolithic costs:** cascading changes, shared state, release lockstep, blast radius, and ambiguous ownership.

A request passing through $N$ services sequentially has latency roughly equal to the sum of each hop plus network/queue overhead. Tail latency can be worse because one slow hop pushes the entire request past its deadline.

If each hop has an independent failure probability $p$, the probability of all $N$ hops succeeding in a simple model is $(1-p)^N$. For example, if each hop succeeds 99.9% of the time, an 8-hop chain has roughly a 99.2% success probability over the same measurement window. This is only an illustrative model; real failures can be correlated and depend on retries, yet it shows how adding hops increases the failure surface.

When one service fails, calling services may retry, hold threads, and trigger cascading failures. A distributed monolith often shows many failure domains on a diagram while having a near-system-wide blast radius.

## 13. Finding Coupling with Dependency Maps

Draw two types of diagrams:

**Runtime dependency graph:** which service calls which service, over what protocol, synchronously or not, and what the critical path is.

**Change/deployment graph:** changes to which service/schema/event force another service to change or deploy.

Example:

    Customer DB schema
       |             |
       v             v
    Order Service  Support Service
       |             |
       v             v
    Checkout API   Admin API

If Customer changing a column forces both Order and Support to deploy, that is data/contract coupling. If Order calls Support API on the critical path, the dependency direction may also be wrong.

An inventory table:

| Relationship | Coupling type | Severity | Evidence |
| --- | --- | --- | --- |
| Order → Customer API | Synchronous | High if on checkout path | Traces, timeouts, p99 |
| Billing → Order DB | Data/shared schema | High | DB audit/query logs |
| Service A/B → common-domain | Code/version | Medium/high | Build graph, release history |
| Order → Notification | Temporal | Unnecessary if waiting on email | Call graph |
| Consumer → Event v1 | Contract | Depends on compatibility | Schema registry/contracts |

You do not need to map the entire system perfectly upfront. Pick one high-coupling capability and measure before and after.

## 14. Choose the Right Bounded Context Before Splitting

A service boundary should be based on:

- Business capability and domain language.
- Aggregate and invariant ownership.
- Rate of change of business rules.
- Data model and lifecycle.
- Scaling/availability/security requirements.
- Team ownership and operational capacity.
- Interactions that genuinely must be synchronous.

If two groups of data always require the same transaction and change together, they may belong to the same bounded context. If a capability can evolve independently behind a clear contract, splitting may be worthwhile.

Do not create a service per table or per CRUD endpoint. Overly granular services increase network hops and coordination overhead, easily creating a distributed monolith at a finer granularity.

## 15. How to Untangle Coupling in Order

A safe roadmap:

1. **Measure the baseline:** release frequency, coordinated release count, dependency hops, shared DB access, change failure rate, p95/p99, and incident blast radius.
2. **Pick one capability:** prioritize a clear business boundary with a real pain point.
3. **Assign an owner:** data, invariants, APIs/events, and the accountable team.
4. **Stabilize contracts:** add compatibility and error semantics.
5. **Separate shared data access:** move writes to the owner and build projections for readers.
6. **Shrink synchronous chains:** move non-essential side effects to async.
7. **Protect runtime:** timeouts, retry budgets, circuit breakers, and bulkheads.
8. **Split build/release pipelines:** independent artifacts, contract tests, and canaries.
9. **Roll out gradually:** migrate one consumer/tenant/cohort, observe, then expand.
10. **Remove legacy coupling:** revoke DB permissions, remove shared DTOs and old endpoints once no dependencies remain.

Do not start by splitting the entire system into dozens of new services. A modular monolith with clarified boundaries is sometimes a sensible intermediate step.

## 16. Expand-Contract to Break Lockstep Releases

A schema/API change can be broken down into compatible steps.

For example, the old database has a `full_name` column, while the new schema wants `given_name` and `family_name`.

**Expand:**

- Add `given_name` and `family_name`, keeping `full_name`.
- Deploy code that can read both formats.
- Write both formats or maintain a canonical source with controlled synchronization.

**Migrate:**

- Backfill historical data.
- Monitor mismatches and records that cannot be split automatically.
- Deploy consumers switching to the new fields.

**Contract:**

- Confirm no readers or writers still use `full_name`.
- Stop writing the old field.
- After the compatibility window, drop `full_name`.

Do not do everything in a single destructive migration. For data that cannot be converted reliably, use quarantine or an approved business rule.

### 16.1. Multiple versions coexisting

During a rollout, the following may run concurrently:

    Provider v1 / Provider v2
    Consumer v1 / Consumer v2

A good contract defines a compatibility matrix showing which versions work together. Old consumers still work once the new provider deploys; the old provider can still run while consumers upgrade if needed.

Compatibility is not just optional fields. It also covers enums, defaults, nullability, semantics, ordering, status codes, and authorization.

## 17. Contract-First and Consumer-Driven Tests

Contract-first defines the API/event before implementation:

- OpenAPI for REST.
- Protobuf for gRPC.
- AsyncAPI/Avro/JSON Schema for events.
- Schema registry and compatibility policy.
- Error catalog and semantics.

Consumer-driven contract tests capture the actual expectations of consumers; the provider runs these tests before release to catch breaking changes.

Example consumer expectations:

- Response always includes `customerId`.
- `displayName` may be null per policy.
- Unknown optional fields are ignored.
- `409` indicates a version conflict.
- `429` includes `Retry-After` if the provider can supply it.

Contract tests do not prove performance, security, or resilience. Integration/load tests and authorization tests are still required.

## 18. Separating Database Ownership

One goal is for each service to write only the data it owns.

Example:

    Order Service -> order_db
    Billing Service -> billing_db
    Inventory Service -> inventory_db
    Customer Service -> customer_db

These do not have to be four separate database servers; they can be separate schemas/roles/databases on the same cluster initially. What must be guaranteed:

- Consumers do not write to another service's tables.
- Read access also has a contract and an owner.
- Owner schema migrations do not break consumers.
- Data projections have explicit freshness and rebuild policies.
- Cross-service references use IDs/contracts rather than physical foreign keys.
- Backups, restores, retention, and access rights are defined per owner.

If a shared cluster is used, resources can still contend. Logical ownership reduces coupling; performance isolation may require dedicated pools, quotas, or shards.

## 19. Replacing Direct DB Reads with APIs or Projections

Not every read requires a synchronous API call.

**Owner API:** when the caller needs fresh data and the provider can serve within the deadline.

**Projection/event:** when query volume is high and eventual consistency is acceptable.

**Snapshot:** when the truth at the time of the transaction must be preserved.

Examples:

- Checkout calls Customer API to validate that an address is currently valid.
- Order stores an address snapshot when the order is confirmed.
- Search consumes `CustomerUpdated` to refresh its index.
- Analytics consumes an event stream or ETL.

Avoid replacing a local SQL query with 10 synchronous API calls. The new contract must fit the use case and latency budget.

## 20. Breaking Synchronous Chains and Moving Side Effects to Async

Before flow:

    Order
      -> Payment
      -> Notification
      -> Analytics
      -> Search Index

If email or analytics does not need confirmation before Order commits, an `OrderConfirmed` event can be emitted after the transaction so consumers process independently.

Transactional Outbox ensures the business record and event intent commit together. Consumers need Inbox/idempotency because delivery can repeat.

For Inventory/Payment, inspect semantics carefully. A command that needs a result before confirming an order may still need request/response or a workflow with a pending state; do not turn it into fire-and-forget just to reduce coupling.

## 21. Reducing Shared Library Coupling

A common library should prioritize:

- Logging/tracing helpers.
- Stable HTTP client configuration.
- Security primitives and protocol utilities.
- Clients generated from OpenAPI/Protobuf.
- Infrequently changing technical abstractions.

Limit sharing of:

- JPA entities and repositories.
- Database migrations.
- Business rules.
- Mutable domain DTOs.
- Enums shared across services without a compatibility policy.

Consumers should own their own models tailored to their use cases. Generated API clients can help keep contracts consistent, but they must be versioned and free of the provider's internal business models.

## 22. Independent Release Pipelines

A service can have a pipeline such as:

    Source change
       |
       v
    Unit tests
       |
       v
    Build immutable artifact
       |
       v
    Contract + integration checks
       |
       v
    Security/image scan
       |
       v
    Deploy canary
       |
       v
    Business health + SLO checks
       |
       v
    Progressive rollout
       |
       v
    Complete / rollback service

To achieve genuine release independence:

- Artifacts are clearly versioned and immutable.
- Configs are compatible with running versions.
- Database migrations follow expand-contract.
- Provider/consumer contract tests are in place.
- Rollbacks do not require all services to revert together.
- Observability attributes errors to specific versions.
- Feature flags have owners, audits, and sunset dates.
- Canaries and stop conditions are defined.

Do not judge autonomy merely by each service having its own pipeline. If every pipeline still waits on a shared release train, coupling remains.

## 23. Canary and Progressive Delivery

When deploying a new contract:

1. Select a small percentage of traffic or a small tenant cohort.
2. Run the new provider version alongside the old version if the architecture supports it.
3. Verify error rate, latency, consumer compatibility, and business outcomes.
4. Expand incrementally.
5. Halt rollout if regressions occur.
6. Roll back the specific service or shift traffic according to policy.

Canaries do not solve fundamental incompatibility. Version compatibility must exist before running multiple versions concurrently.

For commands with side effects, do not send duplicate requests to two versions to compare results. Shadow traffic should only be used for side-effect-free reads or test environments.

## 24. Resilience to Reduce Runtime Coupling

An independent system still needs to call dependencies. The goal is to prevent a dependency failure from automatically becoming a system-wide outage.

Mechanisms:

- **Deadline/timeout:** bound wait time and resource retention.
- **Bounded retries:** retry only transient failures and idempotent commands.
- **Circuit breaker:** stop calling a failing dependency to avoid request accumulation.
- **Bulkhead:** isolate concurrency/pools per dependency or workload.
- **Bounded queue/backpressure:** cap backlogs.
- **Fallback:** use only when consistent with business semantics and freshness policy.
- **Load shedding:** reject non-essential work under overload.
- **Idempotency:** prevent duplicate side effects.
- **Observability:** identify which dependency is failing and its blast radius.

Resilience mitigates the consequences of runtime coupling; it does not replace fixing domain, data, and deployment boundaries.

## 25. Distinguishing Dependency Failures from Business Errors

Example Customer API:

- `400`: invalid request.
- `401`/`403`: authentication/authorization.
- `404`: resource does not exist or cannot be disclosed.
- `409`: conflict/version mismatch.
- `422`: business validation error.
- `429`: quota exceeded.
- `503`/`504`: dependency/service unavailable or timeout per contract.

Do not retry business rejections as if a dependency were failing. Do not fall back authorization to allow. Do not turn a payment timeout into `FAILED` when the external outcome is unknown.

A stable contract needs explicit error codes and semantics rather than leaking provider exception classes.

## 26. Organizational Coupling Is Also an Architectural Problem

If multiple teams jointly own a service or schema, changes require frequent meetings and coordination.

A capability should have an accountable owner for:

- Domain model and invariants.
- API/event contracts.
- Data lifecycle and migrations.
- SLOs, incidents, and on-call.
- Backward compatibility and deprecation.
- Releases and rollbacks.

Team topology directly shapes service boundaries. If the organization lacks the capacity to operate many services independently, over-splitting increases handoffs and slows delivery. Technical boundaries must align with real ownership.

Do not force every team to run a separate physical database if operational capacity is lacking; starting with write permissions, schema ownership, and explicit contracts can be a more practical step.

## 27. Measuring Autonomy After Changes

Do not measure deployment count alone. Track:

| Metric | Question |
| --- | --- |
| Independent deployment rate | How many releases complete without deploying another service? |
| Coordinated release frequency | How often are synchronized releases required, and why? |
| Change lead time | How long from change to production? |
| Change failure rate | What share of releases cause failures or rollbacks? |
| Recovery time | How long to recover a service after a bad deploy? |
| Cross-service change count | How many services must be modified for a single business change? |
| Shared DB access count | How many consumers still directly access the owner's data? |
| Synchronous hop count | How many services does the critical path traverse? |
| Contract breaking changes | How many breaking changes occurred without a compatibility window? |
| Dependency failure blast radius | How many capabilities are impacted by one dependency failure? |
| Ownership clarity | Is there a clear owner for APIs, schemas, events, and on-call? |

Metrics should be tracked by capability and release type. A single large coordinated change does not prove architectural failure; recurring trends are what matter.

## 28. Migration Plan for an Existing Distributed Monolith

A practical plan can be broken into phases:

### Phase 1: map and choose a starting point

- Draw the service call graph and data access graph.
- Review release history to see which services frequently ship together.
- Identify critical paths, shared tables, and shared libraries.
- Choose one capability with a clear domain boundary and measurable pain point.
- Establish baseline SLOs and release metrics.

### Phase 2: stabilize contracts

- Define owner, provider, and consumers.
- Write OpenAPI/AsyncAPI/Protobuf or appropriate schemas.
- Add error models, versioning, authentication, and timeouts.
- Add contract tests.
- Introduce new fields using expand-contract.

### Phase 3: transfer data ownership

- Route the write path through the owner.
- Run backfill and delta capture if needed.
- Reconcile data.
- Switch reads to APIs/projections.
- Revoke direct DB reads/writes when safe.
- Keep rollback boundaries clear.

### Phase 4: reduce runtime coupling

- Remove unnecessary calls from the critical path.
- Move notification/analytics side effects to async.
- Configure timeouts, retry budgets, circuit breakers, and bulkheads.
- Use outbox/inbox/idempotency for event-driven workflows.
- Design business-appropriate degraded modes.

### Phase 5: achieve deployment autonomy

- Build and deploy separate artifacts.
- Test the provider/consumer version matrix.
- Use canary and progressive rollouts.
- Decouple schema migrations with expand-contract.
- Measure independent releases and shrink release trains.

### Phase 6: evaluate and continue

- Compare metrics against the baseline.
- Inspect incident blast radius and rollback behavior.
- Document remaining coupling and its rationale.
- Select the next capability based on actual value.

You do not need to reach perfection in a single refactoring effort. Evolving one boundary at a time lets you learn from production data and limit risk.

## 29. When Should You Return to a Modular Monolith?

Sometimes the best way to resolve a distributed monolith is to consolidate services that lack a reason to exist independently back into a single deployable unit with clear module boundaries.

Signs to consider consolidation:

- Services always change together.
- They belong to the same domain/aggregate and require atomic transactions.
- Each service lacks distinct ownership or scaling needs.
- Network hops add latency without delivering operational benefits.
- The team lacks capacity to operate many deployments.
- Splitting services scatters logic and makes debugging harder.

You can merge code/runtime while keeping module APIs, dependency rules, and schema ownership explicit. A modular monolith can be a solid foundation for splitting again later once domain boundaries mature.

Do not treat reducing service count as a failure. Architectural quality lies in the ability to evolve and operate at reasonable cost.

## 30. Java/Spring Example: Module Boundaries Before Service Extraction

A monolith can organize packages/modules like this:

    commerce
      order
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

Modules only invoke public application interfaces and do not access each other's internal repositories or entities.

Example interface:

    public interface InventoryReservationUseCase {
        ReservationResult reserve(
            ReserveInventoryCommand command
        );
    }

The Order module invokes this use case through its interface. It does not import `InventoryEntity` or `InventoryRepository`.

When Inventory needs to be extracted into its own service, the interface can be backed by an HTTP/gRPC adapter with fewer changes to Order's business use cases. This is the benefit of establishing boundaries before distributing the runtime.

ArchUnit or module build boundaries can enforce dependency direction. Unit/integration tests should verify modules do not illegally access internal packages.

## 31. Example Contract Adapter When Extracting a Service

A consumer-owned interface:

    public interface CustomerProfilePort {
        CheckoutProfile getForCheckout(
            TenantId tenantId,
            CustomerId customerId
        );
    }

Initially the adapter can call an internal module; later, swap the implementation for an HTTP client:

    @Component
    public class HttpCustomerProfileAdapter
            implements CustomerProfilePort {
        private final WebClient client;

        public HttpCustomerProfileAdapter(WebClient client) {
            this.client = client;
        }

        @Override
        public CheckoutProfile getForCheckout(
                TenantId tenantId,
                CustomerId customerId) {
            return client.get()
                .uri("/customers/{id}/checkout-profile",
                     customerId.value())
                .header("X-Tenant-Context", tenantId.value())
                .retrieve()
                .bodyToMono(CheckoutProfile.class)
                .block(Duration.ofMillis(300));
        }
    }

This is a conceptual example; production requires reliable authentication, provider-side authorization, deadline propagation, error mapping, tracing, retry policies, and never trusting unverified tenant headers. Where possible, pass identity/claims using the organization's standardized service-to-service mechanism.

Ports/interfaces decouple implementations, but they do not automatically solve contract semantics or network failures.

## 32. Architectural Decisions to Avoid

- Splitting services solely by table or CRUD endpoint.
- Sharing ORM entities across services.
- Allowing every service to write to a shared database.
- Building long synchronous call chains without deadlines.
- Retrying infinitely when dependencies fail.
- Using fallbacks that violate invariants.
- Moving all communication to events without workflow state.
- Using distributed transactions to preserve every legacy transaction without evaluation.
- Shipping breaking contract changes in a big-bang release.
- Creating separate pipelines while still locking them to a shared release train.
- Using shared libraries instead of API/event contracts.
- Using monorepo vs. polyrepo as the sole criterion for autonomy.
- Keeping legacy adapters without an owner or sunset date.
- Measuring success by service count or container count.
- Revoking shared DB access before inventorying batch jobs, BI, and operational scripts.

## 33. Practical Exercise

An e-commerce platform has the following services:

- Checkout Service calls Order, Customer, Pricing, Inventory, Payment, and Notification in a synchronous chain.
- Services have separate deployments but share a single PostgreSQL cluster and many shared tables.
- DTOs/Entities reside in a `common-domain` library.
- Every schema change requires re-releasing 5 services.
- Releases are typically scheduled in the same session; rolling back one service sometimes breaks response deserialization in another.
- Notification can be sent after the order is confirmed, yet it is currently on the critical path.

**Tasks:**

1. Identify the layers of coupling: domain, data, contract, temporal, deployment, operational, and organizational.
2. Draw the runtime dependency graph and the change/deployment graph.
3. Choose appropriate bounded contexts for Order, Customer, Pricing, Inventory, and Payment.
4. Determine which data is canonical and which is a snapshot/projection.
5. Design a compatible contract to change a field without synchronized releases.
6. Plan how to revoke shared DB writes and migrate direct reads.
7. Move Notification to an event/outbox after commit.
8. Identify which calls must be synchronous and which can be async.
9. Design timeouts, retries, circuit breakers, bulkheads, and fallbacks.
10. Propose rollout/canary and rollback strategies for each service.
11. Pick a module that could be consolidated into a modular monolith if true autonomy is lacking.
12. Define metrics to demonstrate fewer coordinated releases and a smaller blast radius.

**Solution approach:** Start with an inventory and baseline. Assign data ownership by bounded context, apply expand-contract for APIs/schemas, remove shared entities, keep necessary snapshots in Order, route Notification through a transactional outbox, protect synchronous calls on the critical path, then split into independent pipelines and roll out based on compatibility. You do not need to split every capability into a separate deployment if operational cost outweighs the benefit.

## 34. Architecture Evaluation Checklist

### Domain and ownership

- Are service boundaries aligned with business capabilities/bounded contexts?
- Is there a clear owner for each aggregate/table/event?
- Are invariants enforced within the proper owner?
- Are there any shared ORM entities or business rules?
- Do consumers directly query or write to another service's internal database?

### Runtime and resilience

- How many synchronous hops are on the critical path?
- Do dependencies have deadlines/timeouts?
- Do retries have budgets, backoff, and idempotency?
- Do circuit breakers/bulkheads limit blast radius?
- Do fallbacks preserve correct business semantics?
- Does async work have outbox/inbox, bounded queues, and DLQs?
- Are queue lag, connection pools, and business outcomes observed?

### Contracts and releases

- Do API/event contracts have versioning and compatibility policies?
- Are there provider/consumer contract tests?
- Can old and new versions run simultaneously?
- Do database migrations follow expand-contract?
- Does each service have its own artifact and pipeline?
- Are canaries, health/business checks, and independent rollbacks in place?
- Is there a deprecation/sunset policy for old contracts?
- Are coordinated releases justified and documented?

### Organization and operations

- Does a team own the service, data, SLOs, and on-call?
- Are runbooks and incident boundaries clear?
- Do shared dependencies have capacity budgets?
- Are change failure rate and recovery time tracked?
- Can a single service be tested without booting the entire system?
- Does the level of autonomy deliver real benefits relative to distributed costs?

---

**Key takeaway:** A Distributed Monolith occurs when services are separated in deployment yet still must change and operate as one monolith. Root causes typically lie in business boundaries, shared databases, shared models, breaking contracts, and synchronous call chains. Untangling it requires assigning the right owners, making contracts compatible, migrating data in a controlled manner, removing unnecessary dependencies, protecting runtime behavior, and releasing per service. When certain capabilities have no reason to run independently, a modular monolith with clear module boundaries is also a sound architectural choice.
