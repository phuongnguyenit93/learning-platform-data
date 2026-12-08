# Distinguishing Business Autonomy from Infrastructure Independence in Microservices

## Learning Objectives

When designing Microservices, a system can have many containers, many repositories, many databases, and many deployment pipelines yet still be a **distributed monolith**: every small business change forces multiple services to change simultaneously. Conversely, a **modular monolith** can maintain clean business boundaries inside a single process even without separate deployment infrastructure for each module.

The difference stems from two independent questions:

- **Business/domain autonomy:** To what extent does a component own and evolve a business capability, its rules, and its data through explicit contracts?
- **Infrastructure/deployment independence:** To what extent can a component be built, deployed, run, scaled, monitored, and recovered using separate mechanisms?

These two properties reinforce each other but are **not synonymous**. Microservices deliver lasting value only when business boundaries, integration contracts, data ownership, and operational capabilities align with the organization's reasons for splitting the system.

After this lesson, you can:

1. Explain the difference between **business decision autonomy** and **separation of resources or deployment tooling**.
2. Spot a service with its own container that remains tightly coupled to another service's database, rules, contracts, or release schedule.
3. Use **bounded contexts**, business capabilities, invariants, data ownership, and change coupling to evaluate service boundaries.
4. Analyze four combinations of business autonomy and infrastructure independence, along with the practical limits of each quadrant.
5. Choose among a module in a modular monolith, an independent service, or continuing integration across clear boundaries based on verifiable costs and benefits.
6. Build a question set and hands-on exercise to prove a service can change business logic independently under realistic conditions.

**Context:** This lesson belongs to the **Service Boundaries** group of Microservices architecture. “Independence” throughout is always a spectrum and a conditional design goal; no real-world distributed system has zero dependencies.

## 1. Two Concepts Frequently Confused

### 1.1. What Is Business Autonomy?

A component has **business autonomy** when it owns a relatively complete business responsibility and has authority to adjust how that responsibility is fulfilled without continually coordinating internal edits across other components.

Common signs:

- **Clear responsibility:** You can say “Inventory is responsible for reserving and releasing stock” or “Payment is responsible for the payment transaction lifecycle,” rather than “service A handles controllers, service B handles repositories.”
- **Business rules live with the right owner:** Inventory itself ensures it does not reserve beyond available stock; Order does not access Inventory's tables to deduct stock directly.
- **Data have a source of truth:** Each key dataset has one party accountable for its meaning, validity, and write operations. Other components integrate via APIs or events.
- **Controlled contract evolution:** A service can change its algorithms, internal schema, or policies while preserving its contract or offering a compatible migration path for consumers.
- **Clear decisions and ownership:** The domain-owning team understands business needs, makes decisions within its remit, and owns service behavior.
- **Few cascading changes:** A policy change in one bounded context normally does not force multiple contexts to modify code simultaneously.

Autonomy does not mean “each service can do whatever it wants.” A service must still comply with security policies, cross-domain data standards, organizational regulations, contract compatibility obligations, and user commitments. Autonomy is **decision ownership within defined boundaries**, not immunity from all coordination.

### 1.2. What Is Infrastructure Independence?

A component has high **infrastructure independence** when many of its technical decisions and operational lifecycle actions can be performed separately:

- **Build:** Has its own artifact/version without forcing rebuilds of all other components.
- **Deploy:** Can be released, rolled back, and configured separately within supported compatibility bounds.
- **Runtime isolation:** Runs in a separate process or container; one process crashing does not automatically bring down all others.
- **Resource scaling:** CPU, memory, concurrency, and replica counts can be allocated to match that service's load.
- **Data infrastructure:** Has its own schema, database, access accounts, or database engine as required. Physical isolation is an infrastructure decision distinct from data ownership.
- **Operations:** Has corresponding health signals, logging, metrics, tracing, alerts, runbooks, and recovery procedures.
- **Delivery tooling:** Has pipelines, tests, configuration, permissions, and deployment mechanisms clear enough that the service is not arbitrarily tied to a system-wide release schedule.

A service running in a **separate pod within the same Kubernetes cluster** already has a degree of process isolation; that alone does not prove its business logic is independent. Conversely, sharing a logging platform, ingress, message broker, CI platform, or cloud account does not mean a service loses its business autonomy.

### 1.3. Core Differences

| Question | Business Autonomy | Infrastructure Independence |
|---|---|---|
| Primary subject | Capabilities, rules, data, and business decisions | Builds, deployments, processes, resources, operational tooling |
| Typical boundaries | Business capability, bounded context, aggregate/invariant | Process/container, deployment unit, network, cluster, database instance |
| Strong evidence | Changing rules locally with few consumer edits; service owns source of truth | Separate deployment/rollback/scaling can be executed and verified |
| Dependency question | Who must agree or edit code when a policy changes? | Which components must rebuild, release, or operate together? |
| Characteristic failure | Shared schemas, domain logic in multiple places, semantic coupling | Shared processes, lockstep deploys, shared resource or infra bottlenecks |
| How to improve | Adjust bounded contexts, contracts, and data ownership | Separate artifacts/runtimes, pipelines, isolation, and operations |
| Risk if maximized blindly | Splitting domains too finely, rule duplication, ownership disputes | Increased cost, platform fragmentation, excessive infra to manage |

**First takeaway:** “Independently deployable” is a technical capability. “Independently changeable” is an architectural capability tied to how the business is partitioned. With only the first capability, microservices easily become a tightly coupled distributed system.

## 2. Two Axes Create Four Different Scenarios

View **business autonomy** and **infrastructure independence** as two axes rather than two names for the same quality.

| | Low Infrastructure Independence | High Infrastructure Independence |
|---|---|---|
| **High Business Autonomy** | **A. Well-partitioned modular monolith:** Order and Inventory modules have clear responsibilities and internal contracts, yet deploy as one application | **B. Well-bounded microservices:** services own business logic and data and have separate deploy, scale, and recovery capabilities |
| **Low Business Autonomy** | **C. Tightly coupled monolith:** rules mixed across modules, shared data with unclear owners, released as one block | **D. Distributed monolith:** multiple processes/containers/pipelines sharing the same rules or schema; changes require synchronized coordination |

The matrix helps prevent three misconceptions:

1. **A is not inherently inferior to B.** A well-bounded modular monolith is often a sensible starting point when operational and organizational needs do not yet justify distributed overhead.
2. **D is not inherently better than C.** Moving from a tightly coupled monolith to multiple services while keeping business coupling usually adds network failures, latency, and cost without yielding independent change.
3. **B does not mean “every service gets its own dedicated cluster.”** Independence should be defined along dimensions serving goals: deployment, scaling, release, failure isolation, ownership. Sharing a standard platform can support B.

Conceptual diagram:

~~~mermaid
quadrantChart
    title Two Axes of Architectural Independence
    x-axis "High Shared Infrastructure" --> "High Infrastructure Independence"
    y-axis "High Business Coupling" --> "High Business Autonomy"
    quadrant-1 "Well-suited Microservices"
    quadrant-2 "Good Modular Monolith"
    quadrant-3 "Coupled Monolith"
    quadrant-4 "Distributed Monolith"
    "A - Clear domain modules": [0.20, 0.82]
    "B - Sovereign services": [0.82, 0.85]
    "C - Tangled modules": [0.20, 0.16]
    "D - Mechanical containerization": [0.80, 0.15]
~~~

Coordinates are conceptual illustrations only, not quantitative metrics or technology rankings.

### Brief Example of Each Quadrant

**A — Modular monolith:** In a Java application with three separate domain modules, the Order module only uses Inventory's interface; Inventory keeps its reservation rules and internal schema private. Both deploy in a single JAR. Business boundaries are clear while runtime/release remain shared.

**B — Targeted microservices:** Order, Inventory, and Payment have canonical data, versioned contracts, and distinct capabilities; changing stock-holding logic does not require deploying Order if the contract remains compatible. Inventory can scale for stock read/write load without scaling Payment.

**C — Coupled monolith:** `OrderController` checks discount policies, updates inventory, calculates fees, and writes directly to multiple tables. One small change touches many parts; yet it retains in-process transactions and debugging, so structure should be evaluated before splitting.

**D — Distributed monolith:** The functions in C are moved into three containers and three repositories, yet Order still writes directly to the `inventory` table, Payment reads order status via shared SQL, and every schema change forces all three to deploy together. At the network level the system is distributed; in business decision authority it remains tightly coupled.

## 3. Bounded Contexts Are the Basis for Business Autonomy

### 3.1. Business Capabilities Differ from Technical Layers

An unsuitable split:

~~~text
API-Service       → receives HTTP and validates input
Business-Service  → contains all algorithms
Data-Service      → CRUD for every table
~~~

Every ordering or payment feature may traverse all three “services,” while business rules and data do not truly belong to a service with a clear purpose. This structure is **technical layering over the network**, not decomposition by business capability.

A capability-oriented view:

~~~text
Catalog     → product descriptions, display info
Order       → order lifecycle, ordering states
Inventory   → available stock, reservations, reservation releases
Payment     → payment requests, transaction states, reconciliation
Promotion   → conditions and policies for applying promotions
~~~

This does not mean those five items **must** become five microservices. They are candidate bounded contexts for discussion. Scale, rules, invariants, team organization, and change frequency determine whether to keep contexts in one deployable or split them independently.

### 3.2. Bounded Contexts Define Meaning; Services Are One Deployment Option

In Domain-Driven Design, a **bounded context** sets the boundary for a consistent domain model and language. The same term can have different meanings across contexts:

- In **Order**, “order confirmed” means ordering conditions were satisfied under sales policies.
- In **Payment**, “payment succeeded” is the outcome of a financial transaction.
- In **Inventory**, “stock reserved” is an active reservation, not necessarily shipped stock.

If all services share one global `Status` enum or generic `CustomerModel` across all contexts, changing a concept in one domain can break other domains. This dependency is **semantic coupling**, even when code runs in separate containers.

A bounded context can be implemented as **one module**, **one service**, or when clearly justified, **multiple related services**. There is no rigid “one bounded context = one deployment unit” mapping for every system. What must be preserved are model ownership, invariants, and integration contracts.

### 3.3. Aggregates and Invariants Help Find the Right Boundaries

An **invariant** is a rule that must hold true. For example, Inventory disallows reserving more than available stock under policy, Payment prevents recording a logical charge twice, and Order prevents arbitrarily transitioning from CANCELLED back to PENDING.

If an invariant requires an **atomic transaction and immediate consistency check**, consider keeping the rules and required data within **one ownership boundary**. Scattering the same invariant across multiple services can force distributed transactions or complex compensation for every request.

Therefore, before extracting a service, ask:

- Which rules must be consistent **within a single transaction**?
- Which component owns the data needed to verify those rules?
- If another service is slow or disconnected, can this boundary still enforce its core rules?
- Which decisions can genuinely complete locally, and which require a coordination workflow?
- Where coordination is needed, are intermediate states and compensation acceptable?

**Business autonomy does not mean no cross-domain workflows.** It means workflow steps are still executed by the rightful owners through contracts rather than direct internal data access.

## 4. Data Ownership Is Not the Same as Owning a Database Server

The slogan “every microservice must have its own database” easily leads learners to confuse **data ownership** with **database-server isolation**.

### 4.1. Data Ownership Is a Logical and Write-Authority Boundary

Inventory owns `ReserveStock`, `ReleaseReservation`, and `AdjustStock`. No other service may directly update `reservation` or `stock` tables and declare a business outcome on its own. Every meaningful state change must go through Inventory's APIs, commands, or contracted integration mechanisms.

This does not mandate a separate **PostgreSQL server** for every service in every environment. A shared database infrastructure can host separate schemas with isolated access permissions and ownership. However, sharing an instance still creates **operational coupling**: instance upgrades, storage incidents, connection pools, and resource quotas can affect multiple services at once.

Splitting into separate database instances improves certain aspects of resource and operational isolation, yet **does not automatically fix** multiple services reading/writing shared schemas or duplicating the same business rules.

### 4.2. Four Models to Distinguish

| Model | Data Autonomy | Infrastructure Risk | Notes |
|---|---|---|---|
| All services read/write shared tables with no single owner | Low | High shared dependency | Overlapping schemas and logic; easily becomes a distributed monolith |
| Each service owns separate schemas/tables in one DB instance; ACLs block cross-writes | Fairly high if contracts and ownership are enforced | Shared instance/availability | Fits certain stages; requires managing resource contention |
| Each service uses its own database instance, integrating via API/events | High if business boundaries are right | Better resource isolation | Higher deployment, migration, and administration cost |
| Each service has its own DB yet still copies data and syncs rules manually cross-service | Risk of being low | Separate infrastructure | Still coupled semantically, by schema, and by data sync |

The **source of truth** matters more than physical database placement. A read model in Order may replicate some inventory data for display, while the source of truth for reserveable stock remains Inventory. When replicated data lag, interfaces must carry appropriate semantics rather than treating a view as permission to write back.

### 4.3. Database per Service Does Not Mean “No Data Sharing”

Business domains must share **events and owned facts**. For example, Inventory publishes `StockReserved` or `ReservationExpired`; Order updates order status from agreed events. Event contracts must specify identity, version, meaning, and emission conditions.

Do not let Order query Inventory's tables directly just to save an API call if doing so exposes internal structure and creates dependency on schema migrations. For complex cross-domain queries, consider **API composition**, projections/read models, or purpose-built reporting solutions.

## 5. Independent Change Depends on Contracts, Not Just Pipelines

Suppose Inventory has its own artifact and its own Deploy button in CI/CD. Tomorrow the Inventory team changes its reservation policy from “hold immediately” to “hold for 15 minutes with automatic expiration.”

If Order must change SQL querying the reservation table, modify a shared enum, alter expiration logic, and deploy simultaneously to avoid breaking, then separate deployment is merely **technical surface appearance**. The two services lack autonomy over models and contracts.

A good service contract clarifies:

- **Accountability:** Operation names expressing business behavior, e.g., `ReserveInventory` rather than `UpdateInventoryTable`.
- **Preconditions:** Operations may be rejected on out-of-stock, invalid order ID, or quota exceeded.
- **Outcomes and intermediate states:** Accepted, Reserved, Rejected, Expired; how to check undetermined operations.
- **Idempotency:** Idempotency keys and semantics of replaying commands/events.
- **Compatibility:** Schema/API evolution rules (adding optional fields, not arbitrarily changing legacy field meaning, deprecation periods).
- **Operational expectations:** Latency, availability, timeouts, retries, and degradation matching business needs.
- **Access boundary changes:** Consumers are not entitled to call every internal API simply because network connectivity exists.

### Contract Example

~~~http
POST /inventory/reservations
Idempotency-Key: order-O-101-reserve-v1
Content-Type: application/json

{
  "orderId": "O-101",
  "items": [{"sku": "SKU-8", "quantity": 2}]
}
~~~

Illustrative outcome:

~~~json
{
  "reservationId": "RES-501",
  "status": "RESERVED",
  "expiresAt": "2026-11-11T15:30:00Z"
}
~~~

Order only needs to know the reservation contract, reservation ID, status, and expiration deadline. Inventory can change allocation algorithms, warehouse layouts, or internal schemas without forcing Order to change, provided contracts and semantics remain compatible.

**Note:** This is an illustrative contract example, not a mandatory standard. In another flow, `ReserveInventory` might run asynchronously and return `PENDING`/`ACCEPTED` before emitting `StockReserved`. The choice depends on business needs, SLOs, and consistency conditions.

### Consumer-Driven Contract Tests Preserve Autonomy

Autonomy is protected by **compatibility evidence**, not mere promises. Producers should verify that new versions still satisfy valid consumer expectations. Consumers must avoid depending on uncontracted fields or details.

When a service can:

1. Build a new version;
2. Run unit/integration/contract tests;
3. Perform a canary or rolling deployment;
4. Serve supported consumer versions;
5. Roll back if SLOs are breached;

...that is far stronger evidence of **independent delivery** than merely residing in a separate repository.

## 6. End-to-End Example: Order, Inventory, and Payment

Consider a retail system with three capabilities:

| Service/Context | Owned Business Decisions | Source of Truth Data | Representative Contracts |
|---|---|---|---|
| Order | Create/cancel/confirm orders, ordering workflow | Order state, order lines, saga state | `CreateOrder`, `GetOrder`, `OrderConfirmed` |
| Inventory | Sellability, reserve/release stock, reservation expiration | Stock, reservations | `ReserveInventory`, `ReleaseInventory`, `StockReserved` |
| Payment | Initiate, confirm, reconcile, and refund payment transactions | Payment intents, transactions, refunds | `AuthorizePayment`, `GetPaymentStatus`, `PaymentAuthorized` |

All three relate to **one order**, yet they do not co-own **one giant Order model**. Each context can use an `orderId` identifier as a link without writing to the same `orders` table.

### 6.1. A Misaligned Boundary Design

~~~mermaid
flowchart LR
    O["Order Service"] -->|SQL updates stock| DB[("Shared DB: order + stock + payment")]
    I["Inventory Service"] -->|Direct SQL| DB
    P["Payment Service"] -->|Direct SQL| DB
    O -->|Calls Payment after reading Payment table| P
    I -. "Shared model, simultaneous deploy" .-> P
~~~

In this design:

- Order modifies stock directly; Inventory is no longer the enforcer of reservation rules.
- Payment depends on the Orders schema and Order depends on the Payments schema.
- Every service has its own container yet co-owns tables, making it hard to assign blame when data corrupt.
- Schema migrations may require simultaneous releases.
- When the shared database struggles, multiple services suffer despite separate containers.

**The core issue is business and data boundaries**, while shared infrastructure dependencies widen the blast radius of incidents.

### 6.2. Design by Ownership and Contracts

~~~mermaid
flowchart TB
    U["Client"] --> O["Order\nOwns order state"]
    O -->|ReserveInventory| I["Inventory\nOwns reservations"]
    O -->|AuthorizePayment| P["Payment\nOwns transactions"]
    I -->|StockReserved / StockRejected| O
    P -->|PaymentAuthorized / PaymentRejected| O
    O --- OD[("Order-owned data")]
    I --- ID[("Inventory-owned data")]
    P --- PD[("Payment-owned data")]
    subgraph SharedPlatform["Shared Operational Platform"]
      OBS["Logs / Metrics / Traces"]
      DEP["CI/CD / Broker / Ingress"]
    end
    O -.-> OBS
    I -.-> OBS
    P -.-> OBS
~~~

In this approach, data have owners and interactions pass through contracts. Observability, deployment tooling, or brokers may be shared. That is **sharing infrastructure capabilities**, not letting services arbitrarily modify each other's business data.

Order still must **coordinate the workflow**: create the order, request stock reservation, execute payment, confirm or cancel. An orchestrated saga owned by Order can make sense if the workflow is Order's responsibility. What must be avoided is a “central business service” imposing internal rules across every domain.

### 6.3. Changing an Inventory Policy: The Autonomy Test

New requirement: “Reservations automatically expire after a configurable duration.”

**Misaligned boundary design:** Order team edits timers in Order, Inventory team edits the reservation table, Payment team edits payment conditions; all must deploy on the same day. An Inventory domain change causes a ripple effect.

**Ownership-aligned design:**

1. Inventory changes its hold-duration calculation algorithm and handles `Expired`.
2. Inventory keeps publishing compatible contracts with `reservationId`, status, `expiresAt`, and events.
3. Order only handles `ReservationExpired` for orders in `PENDING` state, if ordering rules require it.
4. Payment needs no knowledge of reservation structure or expiration rules, unless a specific cross-domain policy requires coordination.
5. The Inventory team releases new logic while consumers remain compatible; cross-domain contract changes follow versioning plans.

Autonomy appears in **the authority to change reservation rules** and **the number of places requiring edits**. Separate deployability supports releasing that change, yet cannot create ownership if initial boundaries were wrong.

### 6.4. Cross-Domain Changes Are Normal

New requirement: “Confirm Order only when Payment succeeds and Inventory still holds a valid reservation.”

This is a **multi-context process**. Order must coordinate outcomes from two services; business rules may require a saga, a `PENDING` state, and compensation actions. Needing coordination **does not prove splitting services was wrong**. The question is whether boundaries clearly establish who owns each decision, and whether coordination happens through stable contracts.

A genuinely cross-domain change may require multiple teams to collaborate and release ordered updates. **Autonomy does not erase real business dependencies**; it prevents local changes from turning into gratuitous cross-dependencies.

## 7. Infrastructure Independence Has Many Dimensions Beyond “Having Separate Containers”

### 7.1. Build and Source Ownership

Separate repositories do not automatically create business autonomy; using a monorepo does not prevent services from having independent artifacts, ownership, and pipelines. What matters is:

- Being able to determine code owners and which changes affect which services.
- Building and testing one service without editing unrelated code.
- Shared libraries having explicit versioning/compatibility; not forcing all services to bump a shared model/domain library for local changes.
- Artifacts having traceable version identifiers, build sources, and release histories.

A **shared utility library** holding stable logging or primitives differs from a **shared domain model library** holding constantly changing status enums or business rules. The latter easily breeds semantic coupling and release lockstep.

### 7.2. Deployment Independence

A service is independently deployable if a new version works alongside supported running versions of its dependencies without requiring lockstep deployment. That usually requires:

- Backward/forward contract compatibility within a defined window.
- Database migrations following **expand → migrate → contract**, avoiding immediate drops/renames while old consumers remain active.
- Appropriate health checks and deployment strategies (rolling/canary/blue-green as needed).
- Ability to roll back or roll forward when faults occur.
- Explicit versions and update policies for every significant dependency.

**Having separate pipelines** is necessary in many cases, yet insufficient. If every Inventory release waits for Payment to co-change a schema or bump a shared library, effective release independence remains low.

### 7.3. Runtime and Resource Independence

Separating processes/containers allows isolated CPU, memory, connection limits, and replica counts. Yet shared points such as clusters, nodes, VPCs, database instances, brokers, or control planes still create operational dependencies.

Examples:

- Inventory runs 10 replicas, Payment runs 2 replicas: they scale independently.
- Both run on one cluster: a cluster outage can still hit both simultaneously.
- Both have separate DBs yet share one network gateway: the gateway is a shared dependency.
- Both use the same message broker: a broker outage can block cross-domain flows.

A sensible goal is **matching isolation level to SLO requirements and blast radius**, rather than duplicating every piece of infrastructure until costs exceed benefits.

### 7.4. Shared Platform Tooling Can Increase Autonomy

A platform team providing CI templates, secret management, distributed tracing, service discovery, policy-as-code, and deployment “golden paths” can **reduce burden on domain teams**. Business autonomy remains protected if domain teams retain decision authority within contract bounds and the platform does not force all services to release together.

Distinguish between:

- **Shared standards:** Every service must emit metrics, use proper identity mechanisms, and pass security checks. This is necessary governance.
- **Domain decision authority:** Inventory chooses its stock-holding policy, reservation model, and contract upgrade path.
- **Approval bottlenecks:** If every local change requires a central board or manual edits by an infrastructure team, independent delivery is constrained even when code is well-partitioned.

Autonomy is an **accountability model**, not an excuse to bypass security, compliance, or resilience standards.

## 8. Types of Coupling to Check Before Splitting Microservices

“Coupling” is more than importing a class or calling an API. Below are forms that keep business autonomy low even when infrastructure is separated.

| Coupling Type | Symptom | Consequence | Mitigation Direction |
|---|---|---|---|
| **Data coupling** | Service A reads/writes B's internal tables directly | Cross-coupled schema migrations and invariants | Data ownership, APIs/events/read models |
| **Semantic coupling** | Same `Status`/`Order` model reused across contexts | Changing one rule causes misinterpretation elsewhere | Separate models per bounded context, explicit mapping |
| **Temporal coupling** | Every operation requires B, C, D to reply immediately together | Cascading availability and latency dependencies | Identify true sync needs, consider async |
| **Change coupling** | One user story typically edits 4–5 services together | High coordination and regression cost | Adjust boundaries, stabilize contracts |
| **Deployment coupling** | All services must release at matching versions | Loss of independent delivery | Versioning, compatible migrations, contract tests |
| **Organizational coupling** | Unclear decision/on-call owners; repeated cross-team approvals | Slow decisions and ownership gaps | Assign clear domain accountability and coordination paths |
| **Runtime coupling** | Shared limited processes/resources or long synchronous chains | Failures propagate widely | Isolation, timeouts, bulkheads, capacity planning |
| **Build coupling** | Every library change triggers system-wide version bumps | Releases blocked and prone to regressions | Remove shared domain libraries, versioning, semantic contracts |
| **Operational coupling** | One central team must deploy/roll back every service manually | Operational bottleneck | Self-service platform and suitable runbooks |

Not all coupling can be eliminated. An order genuinely involves payment and stock reservation; the contract between Order and Inventory is a **legitimate business dependency**. The goal is eliminating **accidental or unnecessary coupling**, preserving necessary dependencies, and clarifying failure handling.

### The “Change-Together” Test

Pick 5–10 recent or simulated business changes:

1. Change how reservation expiration is calculated.
2. Add a payment status requiring reconciliation.
3. Change eligibility criteria for confirming an order.
4. Change warehouse prioritization algorithms.
5. Add a new promotion type.

For each request, record **which services/modules must change code**, **which contracts change**, **which databases need migrations**, **which services must deploy together**, and **which teams must approve**.

If most **domain-local changes** still consistently modify the same cluster of services, boundaries may be cut too finely or placed poorly. Never merge or split solely by call counts; evaluate business rationale, consistency, performance, and ownership.

## 9. Good Service Boundaries Are Proven Through a Series of Questions

Before treating a component as an independent microservice, answer seven groups of questions.

### 9.1. Business Responsibility

- If asked “what outcome is this service accountable for?”, can the team answer in business language?
- Is any core rule placed in another service merely for coding convenience?
- Do two services currently hold co-authority to modify one key business decision?

A service named `BusinessService` containing all logic for multiple domains is not a bounded context.

### 9.2. Invariant and Data Ownership

- Where is the source of truth? Who has write authority?
- Do replicated data have a clear purpose and acceptable staleness?
- Can a local transaction preserve core invariants, or does every operation require distributed locks/transactions?

### 9.3. Integration Contracts

- Do APIs or events describe **business behavior**, or merely expose internal table structures?
- Do consumers know details of the producer's schema or algorithms?
- Can compatible evolution be verified automatically?

### 9.4. Release Autonomy

- Can a new version of this service deploy while related services continue running older supported versions?
- Does a small edit require synchronized migrations or global feature toggles?
- If this service rolls back, how many other services must roll back?

### 9.5. Fault Tolerance

- If another dependency disconnects, can this service still perform any local functionality?
- Do cross-domain flows have timeouts, retries, idempotency, intermediate states, and reconciliation?
- Does one service failing halt the entire system or only affect related capabilities?

### 9.6. Organizational Ownership

- Which team decides the domain model and business policies?
- Which team staffs on-call and owns the capability's SLOs?
- When cross-domain changes are needed, are contracts, contacts, and processes clear?

### 9.7. Value vs. Cost

- Does independent deploy/scale solve a concrete problem?
- How much new latency, networking cost, distributed data complexity, and operational burden is added?
- Would a modular monolith with clear boundaries suffice at the current stage?

Not every answer needs to be perfect before creating the first service. However, **real constraints** must be identified, prioritized, and measured with evidence after changes.

## 10. Business Autonomy Does Not Mean “Zero Need for Other Services”

A business flow like **placing an order** is a cross-domain business process. Order needs info from Inventory, Payment, and possibly Promotion. Services coordinating does not contradict autonomy if:

- Each service makes valid decisions within its own model and invariants.
- Shared workflows are expressed through explicit contracts and observable states.
- Other services never read/write internal data or directly edit the owner's business rules.
- A local change can be released with minimal coordination.
- When true cross-domain changes occur, involved teams coordinate transparently via versioning, migrations, and release plans.

### Both Choreography and Orchestration Need Responsibility Boundaries

**Choreography:** Services react to events published by other contexts. Simple for small flows, yet global flow can become hard to grasp if every decision is scattered.

**Orchestration:** One component coordinates cross-domain progress, e.g., Order owns the order-creation saga. This makes the flow explicit, though the orchestrator must avoid becoming the owner of Inventory's or Payment's internal rules.

**Do not pick choreography solely for “maximum autonomy.”** Processes need clear semantics for state, compensation, reconciliation, and workflow ownership; the right model depends on business requirements.

### Contracts Do Not Completely Eliminate Runtime Coupling

If Order must call Payment synchronously to reply within 500 ms, both services still depend on each other's availability and latency. That is **temporal coupling**. Never claim total independence merely because contracts are clean. You may need to switch to PENDING/async flows, caches/replicas, or graceful degradation if UX and consistency allow.

## 11. Team Boundaries and Decision Authority

Service boundaries relate to **how teams are organized**, yet there is no hard rule “one team = one service.” One team can own several related services; one large bounded context may need clearer internal division of responsibilities. What matters is avoiding fragmented ownership where a small change crosses multiple teams unnecessarily.

### Three Common Accountability Structures

**Domain/capability teams:** Decide policies, source code, contracts, data, and service quality within a business capability.

**Platform teams:** Build shared capabilities such as pipelines, observability, identity, secret management, and self-service deployment so domain teams do not reinvent them.

**Architecture/security governance teams:** Set system-wide boundaries and rules such as API standards, security, compliance, and reliability; enforcement should be automated wherever possible.

A good structure allows domain teams **to release independently within policy guardrails**. If every timeout tweak or Inventory rule change requires a central team to edit a service and deploy manually, effective independence is low.

**Be careful with the slogan “You build it, you run it”:** Operational ownership must come with access rights, tooling, on-call capacity, and budget. Assigning responsibility without authority or capability to act does not create autonomy.

## 12. When Does Separate Infrastructure Bring Value?

Separating services/runtimes typically makes more sense when one or more of the following needs exist:

1. **Different scaling profiles:** Catalog handles high read traffic; Payment has fewer transactions yet requires strict controls.
2. **Different release cadences:** Inventory changes frequently; Payment needs strict testing and compliance cycles.
3. **Failure isolation:** Failures in image processing or heavy batch jobs must not bottleneck payments.
4. **Genuine technical diversity:** A data-processing workload needs a distinct resource model or runtime.
5. **Permissions and data sensitivity:** A capability has special access, encryption, or operational scope requirements.
6. **Organizational scale:** Multiple teams have stable ownership and need to reduce release dependencies.
7. **Measurable benefits:** Lead time, blast radius, throughput, or change cost improves enough to outweigh distributed overhead.

Conversely, keeping a modular monolith can make sense when the domain is still volatile, the team is small, scaling needs do not differ yet, cross-domain changes are frequent, or the organization lacks observability/deployment maturity for distributed systems.

### What Happens When Infrastructure Is Split Too Early?

- Many network calls for a transaction that was simple inside one process.
- Data that used to use local transactions now require sagas/outboxes/reconciliation.
- Many pipelines, registries, configs, secrets, and incidents to operate.
- Debugging time rises because tracing spans multiple services.
- Teams are forced to coordinate more due to unstable boundaries.
- System scaling cost is disproportionate to actual features.

These costs explain why **defining business boundaries first** is usually beneficial, even when the final decision is not to split runtimes yet.

## 13. How to Evolve from a Modular Monolith to Microservices

You do not need to split the entire system at once. A controlled roadmap:

### Phase 1 — Clarify Boundaries Inside the Source Code

Separate Order, Inventory, and Payment modules by responsibility. Use interfaces/ports, package boundaries, and explicit data access rules. Prevent module A from calling module B's internal repositories. Test local invariants and module dependencies.

**Evidence needed:** Changing Inventory policy does not require editing Order's internal logic, except through defined integration contracts.

### Phase 2 — Measure Actual Dependencies

Observe change history, statistics on modules edited together, cross-module transactions, call graphs, latency, and release needs. Choose a capability with relatively stable boundaries and a clear extraction rationale.

**Evidence needed:** Concrete requirements such as independent scaling/releasing/isolation; added operational costs accounted for.

### Phase 3 — Establish Contracts and Data Ownership

Define business operations and shared data, gradually migrating direct table access to APIs/events or read models. Add versioning, contract tests, and mechanisms safeguarding data in transit.

**Evidence needed:** No producers/consumers remain dependent on internal tables beyond time-boxed transition exceptions.

### Phase 4 — Extract One Capability into a Separate Runtime

Use the **strangler pattern** or API routing points to shift a group of use cases to the new service. Migrate data write authority according to ownership; apply compatible migrations, observability, and rollbacks. If using CDC or transitional sync, specify which party is the source of truth in each phase to avoid uncontrolled dual writes.

**Evidence needed:** The new service handles key use cases and failures; old and new systems do not generate two conflicting sources of truth.

### Phase 5 — Validate Independence with Real Changes

Test changing a local business rule and deploying separately; measure how many services/code owners had to change, how many consumers were affected, release time, and incident scope. If there is no improvement, revisit boundaries or integration design.

**Evidence needed:** At least one local change was released without a chain release, without degrading business correctness.

### Phase 6 — Tune Infrastructure Isolation Level

With data in hand, decide whether to share or separate database instances, brokers, clusters, deployment environments, or capacity. Do not default to splitting infrastructure along every domain boundary; calculate SLOs, blast radius, security, and cost.

**Evidence needed:** Resource isolation decisions are backed by requirements/metrics, not service counts.

## 14. Evaluating Boundaries with Metrics

Autonomy is an architectural concept, yet it can be verified through observation. Do not simply count repositories, microservices, or containers.

| Metric/Signal | What It Measures | Cautious Interpretation |
|---|---|---|
| Services edited in a **local** change | Change coupling | Frequent multi-service edits signal boundary or contract issues |
| Deployments forced to happen together | Deployment coupling | More lockstep releases mean lower delivery independence |
| Frequency of schema/API breaking changes | Contract stability | High breaking changes may indicate an unseparated shared model |
| Lead time from decision to production | Ability to change | Measure across comparable change size/risk; avoid skewed comparisons |
| Cross-team wait time | True team autonomy | Waiting for approvals/shared deploy calendars can be a bottleneck |
| Tasks accessing another data owner directly | Data ownership | Cross-schema query dependencies are warning signs |
| Separation of CPU load, replicas, queues | Independent scaling rights | Valuable when workloads genuinely differ |
| SLOs, recovery time, incident blast radius | Failure isolation | Shared infrastructure can still cause common-mode failures |
| Cost per transaction and operations | Cost of distribution | Splitting services without added value may be counterproductive |

### Scenario-Based Assessment Instead of a Single Score

For each service, run three scenarios:

**Local change:** Adjust an internal policy without changing contracts. Must any other service be edited or deployed?

**Contract change:** Add new data or a new status. Is there a compatibility plan so producer and consumer evolve asynchronously?

**Runtime incident:** The service slows down, restarts, or its database errors. Can the system distinguish affected capabilities, apply graceful degradation, and provide diagnostic tooling?

These three scenarios capture three facets of autonomy: **domain change**, **evolution**, and **operational isolation**.

## 15. Architectural Decision Scenarios

### Scenario A — Small System, Single Team, Many Co-Changing Requirements

A five-person team runs a new product. Business models and boundaries change frequently; many transactions need immediate consistency. Splitting into 12 microservices would raise coordination and operational overhead. Starting with a domain-structured modular monolith with clean interfaces and ownership makes later extraction easy.

**Decision:** Prioritize business boundaries in code; distributed infrastructure is not needed yet.  
**Data to track:** Co-modified modules, performance bottlenecks, release frequency, ownership practices.

### Scenario B — Inventory Has Distinct Load and Change Cadence

Inventory processes high volumes of reservations/stock updates; a dedicated team owns inventory. Contracts are fairly stable, and canonical data are clear. Separating runtime and scaling independently isolates resources, improving throughput and releases.

**Decision:** Consider extracting Inventory once contract tests, idempotency, and observability are in place.  
**Data to track:** Reservation throughput, p95/p99 latency, failed reservations, cost, service availability.

### Scenario C — Every Service Has Its Own Container Yet Shares One Schema

Order, Payment, and Inventory deploy via separate buttons, yet every business flow change must update shared stored procedures and ORM models. Schema migrations force lockstep releases.

**Decision:** Prioritize restoring data ownership, separating contracts, and reducing schema dependencies. Adding separate clusters will not fix root coupling.  
**Data to track:** Shared-table accesses, required joint releases, ownership conflicts.

### Scenario D — Platform Team Provides Shared Infrastructure

Multiple services run on a shared cluster with centralized tracing, secret management, and deployment templates. Each domain team has its own pipelines, release authority, data ownership, and SLAs/SLOs within governance guardrails.

**Decision:** This can represent microservices with high business autonomy despite shared platform tooling. Split dedicated infrastructure only when isolation/SLO/security demands it.  
**Data to track:** Common-mode incidents, platform dependency bottlenecks, self-service deploy success rate.

### Scenario E — Two Services Always Edited and Deployed Together

Pricing and Discount are separate, yet every promotion rule change forces updates to both, sharing calculation state with no clear local decisions.

**Decision:** Check whether they belong in the same bounded context to be merged, or whether contracts need redesign. Do not assume adding more messages/events makes two domains independent.  
**Data to track:** Co-change frequency, business invariants, contract churn, operational overhead.

## 16. Common Misconceptions

**Misconception 1 — “Having its own container means an autonomous microservice.”**  
Containers provide process isolation and resource configuration; business boundaries must be verified separately.

**Misconception 2 — “Every service needs its own dedicated database server.”**  
What matters most is data ownership and control. Physical separation depends on security, operational, performance, and cost needs.

**Misconception 3 — “Using a monorepo prevents independent deployment.”**  
A monorepo can build and deploy individual services separately if dependencies, pipelines, and contracts are designed appropriately.

**Misconception 4 — “Services in separate repos have no coupling.”**  
Separate repos do not prevent semantic coupling, shared schemas, synchronous call chains, or release dependencies.

**Misconception 5 — “One bounded context must map to exactly one process.”**  
A bounded context is a model boundary; a deployable boundary is a technical decision adjustable to load, scale, and operations.

**Misconception 6 — “Autonomy means no shared standards are needed.”**  
Services still need security standards, integration contracts, logging, ownership, and organizational rules. Shared platforms can even increase autonomy.

**Misconception 7 — “Every microservice must use a different technology stack.”**  
Polyglot persistence/stacks are an option when beneficial, not a success criterion. Unnecessary technology diversity raises maintenance costs.

**Misconception 8 — “If two services still call each other, they aren't autonomous.”**  
Cross-domain workflows naturally require coordination. What matters is stable contracts and internal decision authority, not zero connections.

**Misconception 9 — “More services automatically means more scalable.”**  
Increasing service count can increase coordination, network costs, and latency. Proper scaling depends on workloads, boundaries, and resource limits.

**Misconception 10 — “Separating deploys automatically gives independent change.”**  
A service can deploy alone technically yet require coordinated code/schema edits across parties. Measure **independent change**, not just **independent deployment**.

## 17. Hands-On Exercise: Score by Evidence, Not Diagrams

**Prompt:** A commerce system has Catalog, Order, Inventory, and Payment. Currently all reside in one application. The team wants to extract Inventory into a microservice so it can scale as order volume grows.

### Step 1 — Specify the Capability

List Inventory capabilities: read available stock, reserve stock, release stock, expire reservations, and adjust stock after stocktaking. Mark invariants and data needed to make these decisions.

**Output:** A concrete responsibility statement for Inventory, without mentioning database engines or container names.

### Step 2 — Detect Data Dependencies

Check (on a hypothetical model) whether Order directly queries inventory tables or updates stock. Find where reservation logic is duplicated. Draw current data and write-authority diagrams.

**Output:** List of internal dependencies to replace with contracts.

### Step 3 — Design Contracts

Define `ReserveInventory`, `ReleaseReservation`, `GetReservationStatus`, and corresponding outcomes. Choose sync/async based on user experience. Specify idempotency keys, duplicate events, post-commit timeouts, and reconciliation.

**Output:** An API/event contract and a failure-cases table.

### Step 4 — Design Ownership and Operations

Define which team owns business rules, DB/schema, API contracts, SLOs, deployments, and runbooks. Cluster, CI templates, and tracing may be shared; all business writes must go through Inventory.

**Output:** Ownership table across Inventory, Order, and Platform teams.

### Step 5 — Trial a Local Change

Simulate the requirement “Reservations expire after 15 minutes.” Implement the change inside Inventory and run contract tests against current Order. Record how many services needed code edits and deployments.

**Output:** Evidence for or against the claim “Inventory has business autonomy.”

### Step 6 — Trial an Independent Failure

Simulate Inventory being slow or disconnected. Observe how Order responds, which requests time out, which jobs stay pending, and who responds on-call. Measure blast radius and shared resources.

**Output:** Evidence of actual runtime independence and shared dependencies to manage.

### Step 7 — Write an ADR

Record context, options considered (**keep as module / extract service on shared cluster / extract to dedicated infrastructure**), trade-offs, success criteria, and review date.

**Output:** A reviewable decision avoiding the assumption that “having microservices is always better.”

## 18. Service Boundary Assessment Worksheet

Use the table below in workshops. Scoring with numbers is optional; fill in with examples and evidence.

| Criterion | Sign of Good Boundary | Evidence to Collect |
|---|---|---|
| Responsibility | One capability with a clear purpose | List of use cases, decision owner |
| Invariants | Enforcing party is clearly defined | Data and transaction boundaries |
| Data ownership | Exclusive write authority and clear source of truth | ACLs, schema owner, APIs/events |
| Semantic independence | Dedicated bounded context model | Context map, model translation |
| Contract stability | Internal changes do not break consumers | Contract tests, schema compatibility |
| Change coupling | Local changes rarely require editing other services | Co-change history, related PR counts |
| Deployment independence | Can release/roll back a single service | Pipelines, rollout tests, runbooks |
| Resource isolation | Can scale/limit load according to demand | Resource limits, autoscale, load tests |
| Failure isolation | Incidents have predictable blast radius | Traces, outage simulations, SLOs |
| Team ownership | Decision makers and accountable owners are clear | Code owners, on-call, ADRs |
| Cost/benefit | Value of independence outweighs distributed costs | Latency, incident costs, operations |

Conclusion template per boundary:

~~~text
Capability:
Business owner:
Rules/invariants:
Source-of-truth data:
Published contracts:
Mandatory cross-dependencies:
Removable cross-dependencies:
Build/deploy unit:
Shared resources/infrastructure:
Evidence of local changeability:
Evidence of independent deployability:
Risks (latency, transactions, fault isolation):
Current decision:
Conditions for re-evaluation:
~~~

## 19. Review Questions

1. A service has its own repository, container, and database, yet Order must be edited every time Inventory changes its reservation policy. Along which dimensions is that service independent, and what is missing?
2. Why does splitting into `ControllerService`, `BusinessService`, and `DataService` layers usually fail to create good business boundaries?
3. How are a bounded context and a deployable microservice related, yet not equivalent?
4. Does a separate database instance automatically guarantee data ownership? What happens if services still read/write cross-service?
5. Is business autonomy possible inside a modular monolith? Explain how to set interfaces and sources of truth.
6. Why does a shared platform (logging, CI/CD, secrets, ingress) not automatically strip a service of business autonomy?
7. Give one example of a local Inventory change and one genuinely cross-domain Order–Inventory–Payment change. How do coordination requirements differ?
8. How do contract tests and compatible migrations enable release independence?
9. Why can a long chain of synchronous calls yield low fault tolerance even when service boundaries are good?
10. When should two services that keep changing together be merged? What evidence should be gathered before deciding?
11. If Payment requires stricter security and compliance than Catalog, along which infrastructure dimensions would you consider separating it?
12. Through what mechanisms can a platform team help domain teams stay autonomous while maintaining governance?
13. In your assessment, what is the difference between **independent changeability** and **independent deployability**?
14. If the number of microservices doubles yet lead time and release coupling do not improve, where would you investigate root causes?
15. What benefits of a modular monolith make it a sensible choice for a rapidly evolving domain?

## 20. End-of-Lesson Checklist

- [ ] I can define **business autonomy** without naming containers, repositories, or Kubernetes.
- [ ] I can explain **infrastructure independence** across multiple dimensions: build, deploy, runtime, scale, data infra, and operations.
- [ ] I can explain all four quadrants of the matrix, especially the difference between a **good modular monolith** and a **distributed monolith**.
- [ ] I can identify bounded contexts, business capabilities, invariants, and sources of truth for a concrete example.
- [ ] I know why a dedicated database server does not automatically deliver data ownership.
- [ ] I can point out data coupling, semantic coupling, temporal coupling, and deployment coupling with examples.
- [ ] I can specify an API/event contract cleanly enough that consumers need not know the producer's internal schema.
- [ ] I know how to apply the change-together test and contract tests to assess independent change authority.
- [ ] I understand a shared platform can boost autonomy if it provides self-service tooling and clear contracts.
- [ ] I do not assume every bounded context must be a service or every service must have dedicated physical infrastructure.
- [ ] I can explain when to keep a modular monolith and when to extract a capability into a service.
- [ ] I can write an ADR grounded in business, organization, SLOs, latency, risk, and total cost rather than “service count.”

**Key message:** Business autonomy is the ability to **own and evolve a business capability across contract boundaries**. Infrastructure independence is the ability to **package, deploy, scale, and operate** that capability with appropriate isolation. The two axes support each other without replacing one another. Microservices boundaries should start from business domains, data, and decision authority; infrastructure splits are chosen to serve identified and verified needs.
