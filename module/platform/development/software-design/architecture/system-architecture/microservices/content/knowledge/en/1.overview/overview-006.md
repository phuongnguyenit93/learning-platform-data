# Distinguishing Microservices from Merely Splitting an Application or Creating Many APIs

> **Key idea:** Microservices is an approach to dividing a system by **business capabilities and service autonomy**. Having many packages, separately running applications, containers, or REST APIs are only technical artifacts; by themselves they do not prove a system has a microservices architecture.

## 1. What Should You Be Able to Distinguish After This Lesson?

Learners should be able to recognize three setups easily mislabeled as "microservices": a monolithic application organized into many modules; an application exposing many APIs; and multiple separated processes that remain tightly coupled in data, releases, and operations. From there, you can explain why a microservice boundary carries business meaning, deploys relatively independently, and relies on explicit communication contracts.

The central question is not "How many services or endpoints does the system have?" but rather: **When a business capability changes, can the responsible team modify, test, deploy, and operate that part without forcing unrelated parts to change alongside it?**

## 2. Three Ways of Splitting to Distinguish

| Organization Style | Unit of Division | What Is Commonly Seen | Conclusion |
| --- | --- | --- | --- |
| **Modular monolith** | Functional packages/modules inside one application | One artifact and one deployment process; modules have clear internal interfaces | Good modular architecture, **not automatically microservices** |
| **Application with many APIs** | Endpoints, controllers, routes, or HTTP resources | `/users`, `/orders`, `/payments` all running inside one backend | APIs only describe **how it is accessed**, not deployment boundaries |
| **Microservices** | Services owning a relatively complete business capability | Explicit communication contracts, logic/data ownership, and appropriately separated build/deploy/operational lifecycles | A distributed architecture choice with clear benefits and costs |

A **module** is a code organization boundary. An **API** is a communication interface. A **service** in microservices architecture is an ownership and operational boundary for a business capability. These concepts can combine, yet they are not synonymous.

For example, a Spring Boot application containing `UserController`, `OrderController`, and `PaymentController` with dozens of endpoints is still a single application if everything builds into one JAR, shares one database, and deploys under one version.

## 3. What Makes a Microservice Boundary Meaningful?

### 3.1. Split by Business Capability, Not Technical Layer Count

Consider an e-commerce system:

- **Catalog Service** manages product categories, descriptions, and listed prices.
- **Order Service** manages the order lifecycle and ordering statuses.
- **Inventory Service** manages stock levels and reservations/releases.
- **Payment Service** manages payment transactions and payment statuses.

These names are **boundary candidates**, not a mandatory formula. Good boundaries depend on domain language, change patterns, team size, and actual data flows. Splitting into `CustomerControllerService`, `CustomerRepositoryService`, and `CustomerValidationService` just because each class can run in its own process typically creates chained network calls without creating business autonomy.

**Good signal:** a service can state its mission as "responsible for ...", knows which data it owns, and has clear accountability when a business step fails.

### 3.2. Practical Deployment Autonomy

A microservice generally has its own artifact and release pipeline. Updating shipping fee rules should only require releasing the relevant service, provided contracts with consumers are not broken.

"Autonomy" does not mean a service runs with zero dependencies on any other service. A distributed system still has runtime dependencies. What decides it is **reducing forced coordination on change**, maintaining contract compatibility, and containing fault blast radius. If every edit to Inventory forces building, testing, and redeploying Order, Payment, and Catalog together, current boundaries need revisiting.

Likewise, **having many containers, pods, or repositories is not enough**. You can have many containers running components that always release in lockstep—still a distributed monolith.

### 3.3. Data with Explicit Ownership

Each service must have authority over invariants, update rules, and data structures within its domain. For instance, Inventory Service enforces "never reserve more than sellable stock"; Order Service must not directly update inventory tables to bypass that logic.

The **database per service** pattern emphasizes **data ownership**, not forcing every service onto a separate physical database server. Separate databases or schemas on shared infrastructure can work when access permissions and change lifecycles are isolated. What to avoid is multiple services freely reading/writing the same tables, running cross-domain JOINs, or depending on each other's internal migrations.

When another service's data is needed, use API contracts, events, or read replicas with explicit synchronization mechanisms. That way, an internal schema change inside Inventory does not automatically force Order to rewrite SQL.

### 3.4. Contracts and Coupling Levels

Services interact through explicit contracts: REST/gRPC, messages, event schemas, or suitable protocols. Contracts should specify business semantics, formats, errors, timeouts, and backward-compatible evolution.

Two services can communicate over HTTP and still be tightly coupled if one business command requires synchronous round-trips across many fine-grained steps, or if changing an internal field breaks several services. Conversely, synchronous communication **does not automatically disqualify a design as microservices**; evaluate change impact, reliability, and runtime dependency depth.

### 3.5. Operational Ownership

Useful boundaries also show up in independent monitoring, alerting, error handling, and scaling: logs with correlation/trace IDs, per-service metrics, health checks, rollbacks, timeout limits, and retries. Multiple teams can work inside a monorepo, or one team can own multiple services; **team count or repository count is not a defining criterion**. What matters is clear accountability and change authority.

## 4. Illustration: Three Systems with Many APIs Yet Different Natures

### Case A — One Spring Boot Application with Many Endpoints

~~~text
Client
  |
  v
[Spring Boot application]
  |-- /api/products   -> Catalog module
  |-- /api/orders     -> Order module
  |-- /api/payments   -> Payment module
  |
  +-- [One shared application database]
       [One build + one deployment]
~~~

This application may be very well designed: clear modules, clean internal interfaces, fast tests, simple synchronous transactions. Yet having three groups of APIs does not turn it into three microservices. The controllers are simply entry points into one process.

### Case B — Split into Multiple Applications Yet Still Locked Together

~~~text
Client -> API Gateway
             |-- Order App ------+
             |-- Inventory App --+--> [Shared tables / shared writes]
             |-- Payment App ----+
                  |
         [Every change needs a coordinated release]
~~~

The diagram shows three applications and three deployments. However, Order edits inventory tables directly, Payment reads order table structures, and all migrations must deploy simultaneously. When Inventory changes schema, all three applications change together. This is a classic **distributed monolith**: the system pays distributed networking and operational costs while remaining coupled like a single block.

You cannot judge from a box diagram alone: how tables are partitioned across schemas and permissions, whether contracts are stable, and whether deployments are truly independent are the real evidence.

### Case C — Domain-Aligned Services Interacting Through Contracts

~~~text
Client -> Gateway / BFF
              |
              v
        [Order Service] ---- request/event ----> [Inventory Service]
          |  Order data                          |  Inventory data
          |
          +---- payment request/event ---------> [Payment Service]
               order lifecycle                    payment transactions

       Independent change ownership + explicit contracts
       Per-service telemetry, deployments and failure handling
~~~

Order owns orders, Inventory decides stock reservations, and Payment decides transaction status. Services do not directly update each other's tables. An internal Payment change can release independently while preserving compatible contracts. This is a **plausible microservices architecture** if those boundaries and practices are actually enforced, not merely drawn on a diagram.

## 5. How Does an API Differ from a Microservice?

An API is an **interface** used by clients or other components. A microservice may expose many endpoints, one endpoint, consume messages, or only process events. All of the following are valid:

- A monolith exposing 100 REST endpoints: **can still be a monolith**.
- A microservice exposing multiple APIs for the same Order capability: **can still be one microservice**.
- A service handling `PaymentCaptured` events with no public HTTP API: **can still be a microservice**.
- Multiple backend APIs placed behind an API Gateway: **the Gateway is only an entry point**; it does not certify the backend architecture.
- Multiple microservices sharing a logging library or the same Git repository: **not automatically wrong**; check whether the library introduces release coupling.

Confusion arises because microservices **often** use APIs to interact, leading people to equate "many APIs" with "many microservices." The true relationship is: **APIs are interaction mechanisms; microservices are a way of partitioning ownership boundaries and change lifecycles**.

## 6. A Java/Spring Example: HTTP Code Does Not Determine Architecture

Consider the following controller:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderApplicationService orders;

    OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(@RequestBody CreateOrderRequest request) {
        OrderResponse result = orders.placeOrder(request);
        return ResponseEntity.status(201).body(result);
    }
}
~~~

This snippet only shows **an endpoint accepting an order-creation command**. You cannot infer microservices from `@RestController`, the `/api/orders` path, or the name `OrderApplicationService`. You need to check where `OrderApplicationService` lives, who manages the database, how build/deploy works, and how it interacts with Inventory/Payment.

If Order, Inventory, and Payment are modules inside the same Spring Boot app, built into one JAR with in-process transactions, that is a modular monolith. If Order is an independent application owning order status and calling Inventory's public contract to reserve stock, there is stronger evidence of a microservice boundary. Yet if Order still directly `SELECT`/`UPDATE`s Inventory's tables, **simply moving the controller to another process does not eliminate coupling**.

Distinguish between:

~~~text
Inside one application:
OrderController -> OrderApplicationService
                -> InventoryModule.reserve(...)  // internal call
                -> shared transaction if suitable

Across services:
Order API -> Order domain
          -> Inventory contract (HTTP/message)
          -> handle timeout, duplicate, rejection and reconciliation
~~~

The second variant demands networking and data-consistency logic; turning a method call into HTTP is never a "free" transformation.

## 7. Why True Decomposition Is Harder Than Splitting Source Code

### 7.1. Transaction Boundaries Change

In a monolith sharing one database, creating an order and deducting stock can sit in one ACID transaction. When Order and Inventory own separate data, a local transaction in Order cannot automatically guarantee an atomic commit on Inventory's database.

Suppose the workflow runs:

1. Order accepts the request and creates the order in `PENDING` status.
2. Order asks Inventory to reserve stock with a deterministic reservation ID.
3. Inventory accepts or rejects; the outcome is durably saved.
4. Once stock is reserved, Order asks Payment to process the transaction.
5. When Payment succeeds, Order moves to `CONFIRMED`; on failure, Order requests releasing stock or runs the corresponding compensation flow.

This flow is only **an illustrative design**. Exact steps, order acceptance timing, and compensation policies depend on business rules. Never assume a chain of REST calls guarantees atomicity like the old SQL transaction did.

Typical required techniques include **Sagas** or stateful orchestration, **transactional outbox** to publish events consistently with local commits, **idempotency keys** to guard against duplicate retries, and **reconciliation** to repair divergent states. Each service still protects its domain invariants rather than letting another service mutate its data directly.

### 7.2. Networks Always Have Failures and Latency

Calling an in-process method is not equivalent to calling a service over the network. HTTP/messaging can time out, drop connections, succeed while the response is lost, or deliver duplicate messages. Services need deadlines/timeouts, bounded retries (only when operations are safe to repeat), circuit breakers or load limits where appropriate, and fallback strategies.

For example, Payment records a transaction, but Order times out. If Order retries with a new transaction ID and lacks idempotency, the buyer could be charged twice. Calling the system "microservices" does not eliminate this scenario; contract and failure design determine reliability.

### 7.3. End-to-End Flow Observability Is Required

A single request spanning three services produces logs in three places. Without propagating trace/correlation IDs, stitching events together to find root causes becomes very hard. Health checks only report that a process is alive—not that order placement succeeds. You need call-level error and latency tracking, queue depth, retry rates, message age, and stuck business states.

### 7.4. Contract Evolution Must Be Managed

If Order and Inventory release independently, contracts between them must tolerate version skew during upgrades. Use schema/contract tests, backward-compatible field additions, and gradual deprecation policies. Forcing every consumer to upgrade simultaneously whenever a provider adds or alters a field forfeits most of the benefit of independent deployment.

## 8. Common Misconceptions

| Claim | More Accurate Assessment |
| --- | --- |
| "There are 20 APIs, so there are 20 microservices." | Endpoint count says nothing about business or deployment boundaries. |
| "Each controller running in its own Docker container is a microservice." | Containers are packaging units; examine data, contracts, and change authority. |
| "Splitting repositories creates microservices." | Repositories organize source code; they do not guarantee release autonomy. |
| "Using Kafka means microservices; using REST does not." | Protocols do not define the architecture. REST, gRPC, and messaging can all fit. |
| "Every service must have a separate physical database server." | What matters is data ownership and change isolation; infrastructure can be shared cleanly. |
| "One team cannot own multiple services." | Service boundaries and org charts are related, not identical. |
| "Smaller is always better." | Too small creates excessive contracts, latency, and operational cost—usually wrong boundaries. |
| "More processes always scale better." | Helps only when load profiles, hotspots, and resource boundaries align; also adds network overhead. |
| "Microservices is always better than a monolith." | The right architecture depends on scale, pace of change, operational maturity, and domain complexity. |

## 9. How to Spot a "Distributed Monolith"

A system with multiple deployable services showing several of these symptoms warrants scrutiny:

- A minor change forces editing and releasing multiple services together.
- Multiple services directly read/write the same tables or rely on cross-database JOINs.
- Business flows only work when every small service responds immediately; one small outage brings down entire requests.
- Technical layers are split across the network: Controller Service calls Business Service, which calls Repository Service.
- Shared domain or DTO libraries change constantly, forcing every service to upgrade simultaneously.
- Services cannot clearly articulate the invariants and data they own.
- Contract tests, tracing, timeout strategies, or deduplication are missing despite running distributed.

These are **diagnostic signals**, not a rigid "one symptom means failure" rule. Unavoidable coordination happens on major cross-cutting business initiatives. Ask whether that coordination happens constantly or only on genuinely cross-domain changes.

## 10. When to Choose a Modular Monolith Over Microservices

**A modular monolith is a deliberate architectural choice**, well suited when a product still evolves rapidly, domain boundaries are unsettled, the engineering team is small, or operational capacity for many deployments is limited. You gain code separation, unidirectional dependencies, simple transactions, streamlined integration tests, and holistic observability without paying distributed networking taxes.

Microservices can make sense when business capabilities are clear, release cadences diverge, multiple teams need autonomy, load or scaling profiles differ sharply, or certain domains require isolated fault/compliance boundaries. Expected value must outweigh added costs across CI/CD, infrastructure, network failures, consistency, security, tracing, and operations.

A common path forward:

1. Structure modules by business capability and disentangle internal dependencies.
2. Communicate through explicit internal interfaces; forbid modules from mutating another module's data.
3. Measure change frequency, release contention, latency, load, and incidents.
4. Extract only modules with genuine independent-deployment payoff; define contracts, data ownership, and data migration paths upfront.
5. After extraction, verify independent releases and test failure handling under realistic scenarios.

Do not turn every table into a service right away. Data entities often participate in the same invariant; table-driven boundaries easily lead to chatty APIs and unnecessary distributed transactions.

## 11. Practical Questions to Assess an Existing System

When someone says "We moved to microservices," ask for a concrete example of a recent change and check these questions:

1. **Business capability:** Which business behavior does the service own, and who decides its invariants?
2. **Data:** What data does it own? Do other services write to it directly or depend on internal schemas?
3. **Change impact:** When changing a rule specific to this service, which other repositories/artifacts/services must also change?
4. **Deployment:** Can the service deploy and roll back alone while preserving compatible contracts?
5. **Communication:** Are contracts explicit about versioning, errors, timeouts, idempotency, and events?
6. **Failures:** When a dependency slows down or becomes unavailable, how does the system degrade? Can it be observed and recovered?
7. **Operations:** Does the service have dedicated owners, metrics, logs, tracing, and incident procedures?
8. **Payoff:** What measurable value did extraction deliver compared to keeping a modular monolith?

A concrete litmus test: suppose stock-reservation rules change. If only Inventory modifies code, runs contract tests, deploys independently, and Order needs no knowledge of the new schema, the system demonstrates healthy boundaries. If Order and Payment both must edit SQL, rebuild, and deploy at the same time, the service count on a dashboard does not reflect real autonomy.

## 12. Case Studies

**Case 1.** A Spring Boot application has 15 controllers, 80 endpoints, 12 Gradle modules, and one database. Each release builds one JAR.  
**Answer:** This may be a **modular monolith**—there is no basis to call it 12 or 80 microservices. Modularization still has tremendous value.

**Case 2.** Three containers—Orders, Stock, and Billing—run on Kubernetes; all three update the `orders`, `stocks`, and `invoices` tables; releases always follow a single schedule because of shared migrations.  
**Answer:** Strong signs of a **distributed monolith**: distributed deployment yet coupled data and change cycles. The fix starts with ownership boundaries and contracts, not adding more pods.

**Case 3.** Order and Inventory manage separate databases/schemas, never write to each other's tables, use contract APIs, and can deploy separately. Both live in one monorepo, are owned by one team, and use synchronous HTTP for reservation.  
**Answer:** **Could well be microservices**. A monorepo, single team, and synchronous HTTP do not disqualify it. Continue evaluating timeouts, failure handling, data, and actual deployment independence.

**Case 4.** A team wants to extract Pricing into a new service simply because `PricingController` is long, even though all price and promotion changes happen together and traffic volume is small.  
**Answer:** Not enough justification to extract. Clarify the pricing/promotion domain, clean up module design, and measure needs for independence first; controller length alone is not an architectural boundary.

## 13. Takeaways

- **Many endpoints ≠ many microservices.** APIs describe how functionality is invoked.
- **Many packages/modules ≠ many microservices.** Modularization can live inside a single process.
- **Many containers/deployments ≠ automatically good microservices.** Splitting processes while sharing data and release trains can create a distributed monolith.
- **A microservice requires a business boundary, data ownership, explicit contracts, and relatively independent change/deployment.** The system must also tolerate network failures and provide end-to-end observability.
- **Good architecture is judged by real change workflows and operational cost**, not by the number of boxes on a diagram.
