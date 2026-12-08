# Comparing Monolith, Modular Monolith, and Microservices

> **Topic:** Software Design → Architecture → System Architecture → Microservices  
> **Group:** Architecture Selection  
> **Goal:** Distinguish three ways of organizing and deploying a system; understand trade-offs in complexity, scalability, data, reliability, and operations; choose an architecture suited to the real-world context.

## 1. Problem Statement: Choosing an Architecture Is Choosing Trade-Offs

Suppose you are building an e-commerce platform with the following capabilities: product catalog management, shopping cart, ordering, inventory, payments, and notifications. There are at least three ways to organize the system:

1. **Monolith:** the entire application is typically built and deployed as a single unit; components can call one another directly within the same process.
2. **Modular monolith:** still deployed as a single unit, but internally divided into business modules with clear boundaries, interfaces, and data ownership.
3. **Microservices:** the system is split into multiple independent services by business capability; each service has its own deployment cycle and communicates over the network.

No architecture is inherently "more modern and therefore better." The right architecture is one that meets current and anticipated requirements while enabling the development team to evolve the system at an acceptable cost and risk.

**Common misconception:** "Monolith" primarily describes the deployment boundary; "modular" describes the quality of internal separation; "microservices" adds process, network, operational, and deployment autonomy boundaries. A well-designed monolith can still have a strict modular structure.

## 2. The Three Models and Visual Diagrams

### 2.1. Monolith

A single application containing UI/API handling, business logic, and data access code. Functions may be organized into layers or packages, but they are not necessarily isolated by business domain. A build typically produces one artifact, and a release typically deploys the entire application.

~~~mermaid
flowchart TB
    Client[Web / Mobile] --> App
    subgraph App[Monolithic Application - Single Deployment Unit]
        API[API / Controller] --> Catalog[Catalog]
        API --> Orders[Orders]
        API --> Stock[Inventory]
        API --> Payment[Payment]
        Orders --> Stock
        Orders --> Payment
    end
    App --> DB[(Application Database)]
~~~

For example: a Java Spring Boot application with `controller`, `service`, `repository`, and `entity` packages; everything runs in the same JVM, uses one database, and is deployed as a single application. Having multiple packages does not automatically make an application a modular monolith if business boundaries are not enforced.

**Advantages:** fast startup, simple to run and debug, easy to use transactions within a single database, minimal infrastructure to operate, convenient end-to-end testing and early-stage deployment.

**Limitations:** as the codebase and team grow, cross-dependencies can increase; a small change still requires building/deploying the entire application; a resource-exhaustion bug in one part can affect others; it is difficult to scale a capability with a specific load profile without replicating the entire process.

Note: a monolith can still run multiple replicas behind a load balancer. "Monolith" does not mean "only one server."

### 2.2. Modular Monolith

The system remains **a single runtime and deployment unit**, but the code is organized into modules such as Catalog, Orders, Inventory, and Payments. Each module exposes a clear API/contract; external components must not directly access a module's internal classes or private data tables.

~~~mermaid
flowchart TB
    Client[Web / Mobile] --> API[Application - Single Deployment]
    subgraph API
        subgraph Catalog[Catalog Module]
            CatalogAPI[Public API] --> CatalogCore[Internal Logic and Data]
        end
        subgraph Orders[Orders Module]
            OrdersAPI[Public API] --> OrdersCore[Internal Logic and Data]
        end
        subgraph Inventory[Inventory Module]
            InvAPI[Public API] --> InvCore[Internal Logic and Data]
        end
        subgraph Payments[Payments Module]
            PayAPI[Public API] --> PayCore[Internal Logic and Data]
        end
        OrdersAPI --> InvAPI
        OrdersAPI --> PayAPI
    end
~~~

A modular monolith can share **a single physical database** while separating data ownership via schemas, tables, and appropriate access permissions. "Shared database" is not a license for the Orders module to freely modify Inventory tables.

Suggested structure in Java:

~~~text
src/main/java/com/example/shop/
  catalog/
    api/
    internal/
    persistence/
  orders/
    api/
    internal/
    persistence/
  inventory/
    api/
    internal/
    persistence/
  payments/
    api/
    internal/
    persistence/
  bootstrap/
~~~

Here, modules depend only on each other's public interfaces; architectural rules or dependency checks can prevent direct imports from `internal` packages. Modules can be implemented using Java modules, Maven/Gradle subprojects, package visibility, ArchUnit, or automatically verifiable conventions.

**Advantages:** retains most deployment and transaction benefits of a monolith; clarifies business domains; reduces ripple effects of changes; makes internal restructuring easier; provides a solid foundation for extracting services when genuinely needed.

**Limitations:** still deployed together; does not achieve process-level fault isolation; difficult to scale CPU/memory independently per module; boundaries are easily eroded if the team does not maintain dependency and data ownership discipline.

### 2.3. Microservices

Each service owns a relatively independent business capability, runs in its own process, and has its own API/event contract and deployment pipeline. Services typically own their own data; the system uses synchronous communication (HTTP/gRPC) or asynchronous communication (messages/events) to coordinate.

~~~mermaid
flowchart TB
    Client[Web / Mobile] --> Gateway[API Gateway / BFF]
    Gateway --> Catalog[Catalog Service]
    Gateway --> Orders[Order Service]
    Gateway --> Payment[Payment Service]
    Orders -->|Event / API| Inventory[Inventory Service]
    Orders -->|Event / API| Payment
    Catalog --> CDB[(Catalog DB)]
    Orders --> ODB[(Orders DB)]
    Inventory --> IDB[(Inventory DB)]
    Payment --> PDB[(Payment DB)]
~~~

The diagram illustrates **logical data ownership**: databases may reside on the same managed server in the early stages, provided each service controls its own schema and changes. A "service" that shares all tables with another service and must always be released together typically lacks the necessary independence.

**Advantages:** each service can be deployed and scaled independently; service-owning teams have independent decision-making and release authority; failures can be contained with proper isolation and error handling; easier to choose fit-for-purpose technologies per problem when governance overhead permits.

**Limitations:** networking, latency, timeouts, retries, and partial failures become routine concerns; cross-service transactions are complex; requires centralized observability, service-to-service security, contract management, CI/CD, operations, and distributed testing; difficult to debug a flow spanning multiple services.

**Decision point:** microservices pay off when **deployment autonomy and business-domain isolation** generate more value than the cost of distribution.

## 3. Comparison Table by Design and Operational Criteria

| Criterion | Monolith | Modular monolith | Microservices |
|---|---|---|---|
| Deployment unit | One application | One application | Multiple services, each independently releasable |
| Source code boundaries | May be blurry or clear | Clear by business module, ideally with dependency enforcement | Clear by API/event and service ownership |
| Common communication | In-process function calls | Module interface calls, optionally internal events | Network calls or message broker |
| Data | Usually one shared DB, access can be intertwined | May share physical DB, modules own tables/schemas | Dedicated data ownership per service recommended |
| Transactions | ACID within the same DB is relatively convenient | ACID within the same DB remains convenient if boundaries are protected | Cross-service transactions often require sagas, outbox, compensation |
| Communication latency | Low, no internal network hops | Low for internal communication | Includes network latency, serialization, retries, queuing |
| Scaling | Replicate the entire application; can scale with multiple replicas | Replicate the entire application; optimize modules within the same runtime | Scale high-load services independently |
| Feature releases | Usually release the entire application | Release the entire application | Can release independently when contracts and dependencies allow |
| Fault isolation | Risk of failures propagating within the process | Same process-level risk, though code is less entangled | Better isolation possible, though network and dependency failures still propagate |
| Debugging and tracing | Centralized stack traces/logs | Similar to monolith; clear modules aid investigation | Requires distributed tracing, correlation IDs, centralized logs/metrics |
| Testing | Integration is typically straightforward | Unit/module/integration; module rules can be verified | Adds contract testing, resilience, async integration |
| Infrastructure/operational cost | Usually low initially | Usually close to monolith | Higher due to multiple runtimes, pipelines, networking, and observability |
| Team autonomy | Can be constrained by shared releases | Good module assignment, but still released together | High if boundaries and responsibilities are truly independent |
| Architectural evolvability | Difficult when cross-dependencies are large | Relatively easy if modules are well separated | Easy to change internals of one service; harder to change contracts and cross-service flows |

This table describes **common tendencies**, not absolute guarantees. For example, poorly designed microservices can still end up deployed together and sharing data; a well-designed monolith can serve very high traffic using caching, indexing, queues, and horizontal scaling.

## 4. Comparing Through the Same Business Flow: Placing an Order

Consider the **Place Order** operation with the following steps: validate cart, reserve inventory, record order, capture payment, and send notification.

### 4.1. With a Monolith

`OrderService` calls `InventoryService` and `PaymentService` within the same application. If all data updates reside in a single DB, the appropriate parts can run within the same ACID transaction. However, **calling an external payment gateway** does not belong to the internal transaction: payment can succeed while an application timeout still leaves an inconsistent state.

Typical flow:

1. Validate the request and cart state.
2. Inside a DB transaction, create the order and reserve inventory.
3. Commit the data.
4. Execute payment via the external provider using an idempotency key.
5. Record the payment status; if it fails, release the inventory reservation or transition the order to a status requiring handling.
6. Emit an event to send the notification.

Do not place long network calls inside a DB transaction just to make "all steps atomic": doing so holds locks for too long and still does not provide ACID guarantees across external systems.

### 4.2. With a Modular Monolith

The steps are similar, but Orders may only use the public interfaces of Inventory and Payments:

~~~java
public interface InventoryPort {
    ReservationResult reserve(OrderId orderId, List<OrderLine> lines);
    void release(OrderId orderId);
}

public interface PaymentPort {
    PaymentRequestId requestPayment(OrderId orderId, Money amount);
}
~~~

The Orders module does not directly modify internal entities or repositories of Inventory. An internal event such as `OrderPlaced` can be used so the Notifications module reacts to it. Modules must clearly specify whether events execute **within the transaction** or **after commit**, to avoid sending notifications for rolled-back orders.

The greatest value here is **increasing code and business independence before incurring distribution costs**. If Inventory is later extracted into a separate service, the `InventoryPort` interface serves as the seam where the adapter can switch from an in-process call to HTTP/gRPC or messaging. Extraction still requires addressing data, transactions, and operations; it is not automatically just changing the transport.

### 4.3. With Microservices

An asynchronous implementation might look like this:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    participant E as Event Broker
    C->>O: POST /orders (idempotency key)
    O->>O: Create PENDING order
    O->>E: OrderCreated (outbox)
    E->>I: OrderCreated
    I->>I: Reserve stock, deduplicate
    I->>E: StockReserved / StockRejected
    E->>O: Inventory result
    O->>E: PaymentRequested (if stock reserved)
    E->>P: PaymentRequested
    P->>P: Call payment provider with idempotency
    P->>E: PaymentSucceeded / PaymentFailed
    E->>O: Payment result
    O->>O: CONFIRMED or CANCELLED
~~~

The flow needs an explicit **state machine**: `PENDING` → `STOCK_RESERVED` → `CONFIRMED`, or `PENDING` → `CANCELLED`, or a pending-reconciliation state when the payment outcome is uncertain. Every consumer must tolerate **at-least-once delivery**, storing event IDs or operation IDs to handle duplicates safely.

If stock was reserved but payment fails, a compensating action can release the stock. If payment was captured but the order must be canceled, the business may require a refund; this cannot be treated like rolling back an SQL transaction.

### 4.4. Lessons on Data Consistency

- **Within a single DB:** ACID transactions help preserve local invariants, but do not inherently cover external APIs or message brokers.
- **Across services:** accept periods where state is not yet synchronized; design for eventual consistency, retries, timeouts, compensation, and reconciliation processes.
- **Transactional outbox:** write business state and an event record in the same local DB transaction of a service; a relay process publishes the event to the broker afterward. This reduces the risk of "committed but event lost."
- **Idempotency:** resending the same command must not create duplicate orders, charge twice, or double-reserve stock. A unique key and persisted processing results are required.
- **Read model:** screens aggregating data from multiple services can use API composition, projections, or CQRS. Avoid directly joining into another service's private DB.

Choosing microservices because "splitting every DB scales well" backfires if business operations require dozens of cross-boundary transactions; this is often a sign of poorly drawn service boundaries.

## 5. Four Perspectives That Often Determine Success

### 5.1. Business Boundaries Matter More Than Service Count

Start from **business capabilities** and **bounded contexts**: Catalog defines products; Inventory manages stock and reservations; Orders manages the order lifecycle; Payments manages payment processing. The same term can have different meanings across two contexts (for example, "display price" in Catalog versus "locked-in price" in Orders).

Signs of good boundaries: clear responsibility, single-owner data, internal changes rarely forcing other sides to change, relatively stable APIs, and domain invariants that can be enforced locally. A service per table or per technical layer (controller service, database service) usually produces chatty communication and high coupling.

**Principle:** group by what needs to change together. Operations that routinely require a single transaction or share strong invariants should be considered for the same consistency boundary.

### 5.2. Distribution Introduces New Failure Modes

Within the same process, calling a function normally either returns or throws an exception. Over a network, a timeout might mean the request never arrived, succeeded with a lost response, or is still in progress. Therefore, you need:

- Bounded timeouts, deadline propagation, and retries with backoff/jitter when safe.
- Circuit breakers and bulkheads for dependencies that risk exhausting resources.
- Idempotency keys and well-defined behavior when clients resend requests.
- Correlation IDs, distributed tracing, structured logs, and metrics for latency, errors, and queue lag.
- Versioned contracts with forward/backward compatibility policies around releases.

Putting an application into multiple containers does not isolate faults automatically. If every request still makes long synchronous chains `A → B → C → D`, an incident in D can bring down many upstream flows.

### 5.3. Scalability: Measure Before Splitting

For example, only product search consumes heavy CPU, while order creation requires strong transactions. Microservices allow scaling Catalog Search to many instances without replicating Payments. However, a monolith can also add replicas, caching, indexes, read replicas, background workers, or offload heavy work to queues.

Before splitting, measure **throughput, CPU/memory, p95/p99 latency, queue depth, cost per request, data growth, and load patterns over time**. If the bottleneck is an unindexed SQL query, splitting services usually will not fix the root cause.

### 5.4. Organization and Operations

A small team with one repository, one pipeline, and a shared release cadence usually benefits from a modular monolith. Multiple independent teams with relatively stable owned domains and different release schedules can benefit from microservices.

However, "one service per team" only works when that team genuinely owns building, operating, and handling incidents for it. If cross-team meetings are still required to change a field and deploy five services simultaneously, technical boundaries do not deliver real autonomy.

Operational capabilities that should exist beforehand or alongside splitting: automated CI/CD, IaC, secrets management, service discovery or routing, centralized observability, on-call/incident response, rollout/rollback, and API contract governance.

## 6. Choosing by Context: Practical Examples

| Context | Suitable direction | Rationale and conditions |
|---|---|---|
| MVP, new product, small team, unstable business domain | Modular monolith or well-structured monolith | Low deployment cost, fast experimentation; keep boundaries clear enough to avoid unbounded coupling |
| Product with multiple domains sharing a release schedule, moderate load | Modular monolith | Isolates changes in code while keeping transactions and operations simple |
| Multiple teams owning distinct domains, different release cadences, mature DevOps | Microservices | Deployment autonomy delivers clear value; must accept coordination and network costs |
| One independent, very high-load workload, e.g., image processing or search | Extract that specific workload/service when needed | Scale the hot part with specialized resources; the rest can remain a modular monolith |
| Business logic requiring invariants across multiple entities and tight transactions | Prefer staying within the same transaction boundary | Avoid turning straightforward business logic into complex sagas |
| Legacy system with dense cross-dependencies | Clarify modules first, extract incrementally with measurement | Cutting straight into services easily creates a distributed monolith |

Concrete examples:

**E-commerce startup with 6 engineers:** choose a modular monolith with Catalog, Orders, Inventory, and Payments modules, one pipeline, and one DB with tables owned by each module. Distributed systems overhead typically outweighs independent-release value at this stage.

**Multi-country platform, 8 development teams:** if Catalog, Checkout, Fulfillment, and Billing have different load profiles, release speeds, and operational responsibilities, bounded contexts can be extracted into services. Stable contracts, clear ownership, events/observability, and real deployment autonomy must be demonstrated.

**Online learning platform:** course management, accounts, and billing can live in a modular monolith; video transcoding runs as a separate worker/service due to distinct CPU usage, processing duration, and retry needs. There is no need to turn every module into a microservice at once.

## 7. An Actionable Decision Framework

Start with measurable requirements:

1. **Product requirements:** number of business domains, rate of change, domain stability, consistency requirements, SLA/SLO.
2. **Team scale:** number of teams needing independent deploys, cross-team coordination level, on-call and production management capability.
3. **Load characteristics:** where bottlenecks lie, load variability, differing scaling needs, infrastructure budget.
4. **Data and integrations:** which transactions must be atomic, number of external APIs, identity management, cross-domain reporting.
5. **Operational maturity:** deployment automation, monitoring, tracing, rollback, security controls, and schema migration.
6. **Reversibility:** if choosing a modular monolith, can module boundaries be designed clearly enough to extract later without a full rewrite?

You can score each option relatively on a 1–5 scale and assign weights to each criterion. For instance, a small team prioritizing time-to-market and low operational overhead will weight simplicity and domain flexibility higher; a large organization will weight release autonomy and per-domain scaling higher. **Scores are a tool to clarify reasoning, not a substitute for real data.**

### Questions to Answer Before Deciding on Microservices

- Is there a service that needs independent releases frequently enough that shared releases create a measurable bottleneck?
- Is there a domain that must scale resources along a markedly different load pattern from the rest?
- Are data boundaries and ownership clear, or will services mutate the same tables?
- Can the system tolerate eventual consistency and does it have compensation/reconciliation processes?
- Can the team handle tracing, network failures, rollbacks, and compatible contracts?
- Is the increased operational cost smaller than the business value gained?

If the answer to most questions is still "unknown," maintaining a well-bounded modular monolith is a sound choice to gather evidence.

## 8. Path from Monolith to Modular Monolith, Then Selective Extraction

Do not treat the three models as three mandatory stages. However, when an existing monolith is hard to change, modularizing first usually reduces risk:

**Step 1 — Map domains and dependencies.** Identify who owns each function and piece of data; map transaction flows, direct calls, cross-accessed tables, and operational hotspots.

**Step 2 — Establish module boundaries.** Place business logic into packages/modules by bounded context; expose clear interfaces; restrict imports into `internal`; add automated dependency checks where appropriate.

**Step 3 — Separate data ownership.** Each module has its own repository/schema/tables and does not write to another module's data. Design DTO/query interfaces or events to provide needed data. Plan schema migrations carefully.

**Step 4 — Clarify events and transactions.** Identify operations requiring strong consistency, operations that can be async, and recovery paths when a step fails. Design idempotency, outbox, and state machines where boundaries may be distributed.

**Step 5 — Extract one service with quantitative justification.** Choose a low-dependency domain with a clear need for separate deployment or scaling; use Strangler Fig to gradually shift traffic via adapters/APIs. A module with heavy cross-table joins is usually a poor extraction candidate.

**Step 6 — Run in parallel, measure, and adjust.** Apply canary releases and observe latency, error rates, operational costs, and release independence. Extract further only when benefits are proven; keep other parts in the modular monolith if they operate well.

### Changes to Anticipate When Extracting a Service

| Before extraction | After extraction |
|---|---|
| Internal function calls | Versioned APIs, timeouts, network errors, service-to-service auth |
| Single DB transaction | Local transactions + workflows/events + compensation when needed |
| Direct table joins | API composition, event projections, or read models |
| Single pipeline | Separate pipelines and rollouts, contract compatibility |
| Debugging in a single process | Cross-service trace IDs, distributed logs/metrics |
| Single DB access model | Each service enforces its own data access controls |
| Simultaneous refactoring in one repo | Forward/backward-compatible schema/contract evolution |

## 9. Anti-Patterns to Avoid

**Big Ball of Mud:** a monolith where every layer calls every other directly and data has no owner. The issue is dependency structure; increasing service count will not fix it on its own.

**Distributed monolith:** multiple services that must be deployed together, rely on long synchronous call chains, share schemas, or break the whole system when a contract changes. The system pays the full cost of distribution without gaining autonomy.

**Overly granular table-based services:** `ProductService`, `PriceService`, `CategoryService`, etc., constantly calling one another for a single simple request. This indicates splitting by entity/technical slice rather than business capability.

**Shared database with cross-writes:** service A directly updates B's tables, forcing B's schema migrations to require A's approval. Publish contracts and enforce data ownership instead.

**Synchronous everything:** every business step makes chained HTTP calls, rapidly driving up p99 latency and timeout risk. Only keep synchronous what the user needs immediately; consider asynchronous processing where appropriate.

**Stateless eventual consistency:** emitting an event and assuming everything will succeed, without recording pending or failure states. Use stateful workflows, safe retries, dead-letter handling, and reconciliation.

**Extracting services purely for hype:** having no metrics on shared-release costs, load bottlenecks, or ownership. The usual result is higher cost without improving lead time or reliability.

## 10. Practice: Designing a Sample System

Suppose the requirements are:

- 8 engineers, two closely collaborating teams, one product with 30,000 daily active users.
- Modules: Accounts, Catalog, Orders, Inventory, Payments, Notifications.
- Goals: rapid business iteration, consistent ordering flow, limited operational budget.
- Notifications send emails via an external provider and can tolerate a few minutes of delay; Catalog is read-heavy, while Orders has fewer writes.

A sensible starting design is a **modular monolith**:

~~~text
                        [Web / Mobile]
                              |
                    [Application / API]
                              |
       +-----------+----------+-----------+-----------+
       |           |          |           |           |
    Accounts     Catalog    Orders     Inventory    Payments
                              |
                       [Domain Events]
                              |
                         Notifications
                              |
                        [Email Provider]

     Single deployment artifact; modules maintain clear ownership.
     A queue/worker can be used for email without splitting every module.
~~~

Suggested implementation decisions:

1. Separate packages/modules by capability; disallow Orders from directly accessing Inventory tables.
2. Define transactions and invariants for orders and stock reservations; external payment capture requires idempotency and reconciliation.
3. Use async processing for emails, with retries and delivery-status logging.
4. Optimize Catalog with indexes/caching and replicate the application if load grows; measure before creating a separate Catalog Service.
5. Track change lead time, release frequency, deployment failures, p95/p99 latency, and operational costs.
6. When one team needs to release Catalog frequently without impacting Checkout, or Catalog load diverges sharply, evaluate extracting Catalog/Search based on evidence.

**Conversely:** if the system has 10 independent teams, each releasing multiple times per day, with stable business boundaries and a mature operational platform, building a set of microservices aligned with bounded contexts from the start can make sense. There is no need to start with a monolith "just to follow a rule."

## 11. Evaluating the Architecture in Production

Do not just count containers/services. Look at metrics tied to goals:

| Goal | Measurable signals |
|---|---|
| Faster changes | Commit-to-production lead time; release frequency; number of teams coordinating per change |
| Higher reliability | SLO attainment; error budget; request error rate; incident detection and recovery time |
| Better performance | p95/p99 latency by user journey; throughput; CPU/memory/connection saturation |
| More economical scaling | Infrastructure cost per transaction; idle resource share; replicas needed per load increase |
| More accurate data | Transactions needing reconciliation; duplicate event processing; sync lag; failed compensations |
| Real autonomy | Independent deploy rate; breaking contract changes; team ownership level |

If after extracting services, lead time has not decreased, incidents increase, and teams still must release together, revisit boundaries and dependency patterns instead of splitting further.

## 12. Conclusion and Key Takeaways

- **Monolith** optimizes for deployment simplicity and internal communication; easy to start, but requires controlling coupling as the system grows.
- **Modular monolith** enforces clear business boundaries within the same application; often balances evolvability and operational complexity well.
- **Microservices** deliver value through deployment independence, scaling, and team ownership; in return, you must solve the inherent challenges of distributed systems.

A sound choice starts from **business boundaries, consistency requirements, load metrics, team structure, and operational capability**. Optimize for ease of change across the whole system, not for the number of services. When there is not yet strong evidence for distribution, a modular monolith with module APIs, data ownership, and dependency checks is a solid foundation; when the need is clear, extract individual services with properly designed data and operations.