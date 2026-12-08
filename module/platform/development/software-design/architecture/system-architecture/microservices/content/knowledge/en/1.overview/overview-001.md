# What Is Microservices Architecture?

## 1. Concept

**Microservices (microservices architecture)** is a way of organizing a software system into multiple relatively small services, where each service is responsible for a **clear business capability** and can be developed, deployed, and operated independently to an appropriate degree. Services collaborate through published communication contracts, typically synchronous APIs or asynchronous messages/events.

The word "micro" does not prescribe a specific number of lines of code, Java classes, or endpoints. The core idea is **boundaries of responsibility and degree of independence**: ideally, a change in order management should not force modifying, building, and deploying the entire payment, product catalog, or notification system.

A service in this architecture typically has:

- **Dedicated business responsibility**: for example, order management, payment, inventory, or customer identity.
- **Explicit communication contract**: REST, gRPC, message/event, or an equivalent mechanism; service consumers depend on the contract rather than internal code structure.
- **Ownership of data and business rules**: other services do not arbitrarily read or write its internal data tables.
- **Relatively independent deployment lifecycle**: its own pipeline, versioning, scaling capability, and rollback when the organization and infrastructure allow.
- **Observability and failure handling**: logs, metrics, tracing, timeouts, retries, and safeguards, because communication now crosses process boundaries.

Microservices is a **distributed architecture choice**. Splitting into multiple separately running applications is only the external manifestation; if all applications still share a database schema, deploy simultaneously, and change in lockstep, the system may simply be a **distributed monolith**.

## 2. Visualizing Through an E-Commerce System

Suppose an e-commerce platform has four core capabilities:

| Service | Primary Responsibility | Example Owned Data |
| --- | --- | --- |
| Catalog Service | Publish product information, categories, and listed prices | Products, categories, display attributes |
| Order Service | Accept orders, manage order states and rules | Orders, line items, status history |
| Inventory Service | Check, reserve, and release inventory | Stock levels, reserved quantities, warehouse transactions |
| Payment Service | Create payment requests, record outcomes and refunds | Payment transactions, processing status |

Each service can be a separate application. Web/mobile interfaces only call the necessary APIs, usually through an API Gateway or a Backend for Frontend (BFF) layer. A message broker can route events between services.

~~~mermaid
flowchart LR
    UI["Web / Mobile"] --> GW["API Gateway / BFF"]
    GW --> CAT["Catalog Service"]
    GW --> ORD["Order Service"]
    ORD <-->|"Contract-based API"| INV["Inventory Service"]
    ORD -->|"OrderCreated"| BUS[("Event Broker")]
    BUS --> PAY["Payment Service"]
    ORD --> ODB[("Order DB")]
    INV --> IDB[("Inventory DB")]
    PAY --> PDB[("Payment DB")]
    CAT --> CDB[("Catalog DB")]
~~~

This is an **illustrative diagram**, not a fixed template. A real system might use asynchronous communication for inventory reservation, use a workflow coordinator, or combine some capabilities when scale is still small. Not every call needs to go through a gateway, and not every service needs its own physical server.

### An Order Placement Journey

A simple flow might proceed as follows:

1. The customer sends an order creation request to Order Service; Order Service creates the order in **PENDING** status and returns the order ID.
2. Order Service asks Inventory Service to **reserve inventory** for the order ID. Inventory Service checks and updates stock within its own local transaction.
3. Once reservation succeeds, the system initiates payment through Payment Service. Payment Service records the outcome from the payment provider in a way that safely handles duplicate callbacks.
4. If payment succeeds, Order Service transitions the order to **CONFIRMED**. If it fails or expires, the workflow requests releasing the reserved inventory and transitions the order to an appropriate failure state.

The workflow spans multiple services, so it cannot be treated as a single SQL transaction. If the payment step fails after inventory reservation succeeds, the system needs a **compensating action** and intermediate state tracking. This is one reason microservices require more careful operational design than a monolithic application.

## 3. A "Service" Is a Business Boundary, Not a Code Layer

A common misconception is splitting every entity, table, or controller into its own microservice. Dividing a system that way easily produces many network calls for an operation that previously needed only a single local transaction.

A better design approach is to examine **business capability** and **bounded context**:

- **Business capability**: what the organization needs to do, such as calculating shipping fees, processing payments, or managing inventory.
- **Bounded context**: the scope within which a business model and terminology have consistent meaning. "Product" in Catalog may represent merchandising information, whereas in Inventory it is primarily a SKU and available quantity.
- **High cohesion**: rules that change together should stay close together, within the same service when appropriate.
- **Low coupling**: an internal change in service A does not force service B to change as long as the contract remains stable.

For example, **Order Service** can store a snapshot of the product name and locked-in price at the time of purchase to preserve invoice history. It does not need to call Catalog Service every time an old order is displayed, and it should not modify Catalog tables to "sync" transaction prices.

A new system does not necessarily find the exact boundaries from day one. Observe where requirements frequently change together, who owns the rules, which operations require atomicity, and which calls between parts have high frequency before deciding to split.

## 4. Defining Characteristics

| Aspect | Practical Meaning | Things to Watch Out For |
| --- | --- | --- |
| Independent deployment | Order Service can be released without redeploying Catalog Service when the contract has not changed | Pipelines, versioning, migrations, and backward compatibility must be reliable |
| Data ownership | Each service controls its own data and invariants | Do not join directly across another service's database; use APIs, events, or read models |
| Contract-based communication | Teams interact via agreed APIs and event schemas | Manage compatibility, timeouts, errors, and schema changes |
| On-demand scaling | Increase instances of services under high load | Bottlenecks may lie in the database, broker, or downstream services |
| Fault isolation | A failure in one service may avoid bringing down the entire system | Must design timeouts, bulkheads, degraded modes, and resource limits |
| Team autonomy | A team can own one or a few services end-to-end | Requires shared standards for security, logging, operations, and on-call ownership |
| Controlled technology diversity | Each service can pick an appropriate storage/runtime | Too many stacks increase skill and operational overhead |

**Independence is a goal of degree, not an absolute guarantee.** A major change to an inter-service contract may still require coordination, and a system with tangled synchronous dependencies can still suffer cascading failures.

## 5. Communication Between Microservices

### 5.1. Synchronous: Request/Response

For example, Order Service calls Inventory Service over HTTP or gRPC to reserve stock:

~~~http
POST /v1/reservations
Content-Type: application/json
Idempotency-Key: reserve-order-8421

{
  "orderId": "8421",
  "items": [
    { "sku": "BK-01", "quantity": 2 }
  ]
}
~~~

A successful response can contain a reservation ID and hold expiration. An out-of-stock response should be a clear business outcome; a network timeout, by contrast, is an **uncertain outcome** state. On timeout, the caller should not assume "not processed" and create another reservation.

The advantage of synchronous communication is that it is easy to understand and convenient when an immediate result is needed. The downside is that response time and availability depend on the called service. A chain A → B → C → D exposes the incoming request to the latency and failure risk of the entire chain.

Essential principles: set **timeouts**, use bounded retries with backoff when appropriate, support idempotency, avoid blindly retrying every error, bound waiting resources, and provide a way to return a provisional state when a dependency is unavailable.

### 5.2. Asynchronous: Message/Event

A service can publish an event representing **a fact that has happened**:

~~~json
{
  "eventId": "evt-391",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-01-15T10:30:00Z",
  "orderId": "8421",
  "customerId": "c-17",
  "totalAmount": 250000,
  "currency": "VND"
}
~~~

Shipping Service or Notification Service can receive the event and perform its part of the work. The publisher does not have to wait for all consumers to finish processing before responding to the customer.

Advantages: reduces runtime temporal coupling, absorbs load via queues, and supports long-running workflows. In return, the system must handle delayed, duplicate, and out-of-order messages, failures, retries, dead-letter queues, and schema versions. **"At least once" often leads to potential duplicate processing**, so consumers should be idempotent; do not rely on the assumption that each event arrives exactly once.

Distinguish between:

- **Command**: a request for another party to perform an action, such as "ReserveInventory".
- **Event**: a notification of something that already happened, such as "InventoryReserved".
- **Query**: retrieving data or state, implying no side effects.

There is no rule that all communication must use a message broker. Choose synchronous when a direct response is needed, asynchronous when decoupled execution fits, and avoid building an event pipeline just to pass simple data.

## 6. Data and Consistency

### 6.1. Database per Service Is an Ownership Principle, Not Necessarily a Separate Server

Each service is the sole authority permitted to mutate the data it owns. Two services **can share the same database infrastructure** in an early stage, but they should separate schemas/access permissions and forbid direct dependencies on each other's internal tables. Data ownership does not necessarily mean each service has a dedicated database server.

For example, Order Service does not directly run SQL queries against Inventory Service's stock table. If it needs current stock counts, it calls Inventory's API; if fast aggregated reporting is needed, the system can build a read model from events.

### 6.2. No Single ACID Transaction Across the Entire Workflow

In a monolith with a single database, multiple steps can run inside one transaction. In microservices, each service typically commits its own transaction. The system-wide result may be **eventual consistency**: information updates across different services at different times.

This requires explicitly clarifying:

- Which state is considered **confirmed** to the user, and which state is still processing?
- If an event has been published but not yet processed by a consumer, what does the UI return?
- How does the system detect and reconcile data discrepancies?
- Which invariants must be enforced **immediately within a local transaction**, such as never allowing negative reserved quantities?

Avoid displaying "Payment succeeded" merely because a payment request was sent; rely on a confirmed and durably persisted outcome.

### 6.3. Saga, Outbox, and Idempotency

**Saga** manages a sequence of local transactions with subsequent steps and compensating actions on failure. It can be organized via *orchestration* (a coordinator drives the workflow) or *choreography* (participants react to events). A Saga **cannot automatically roll back every real-world side effect**; refunds, sending emails, and shipping have their own business constraints.

**Transactional Outbox** reduces the risk of "committed data but forgot to publish the event": the service writes the business change and an outbox record within the **same local transaction**, after which a publisher reads the outbox to send to the broker. Duplicate prevention is still required at the consumer.

**Idempotency** means processing the same request multiple times produces no unintended additional side effects. For example, two payment requests with the same idempotency key must reference the same business outcome rather than charging twice. Keys, storage scope, expiration, in-progress states, and how duplicate responses are returned must be designed explicitly.

These three techniques solve different problems and are often combined when a workflow spans multiple services.

## 7. Deploying and Operating a Distributed System

Microservices shift part of the complexity from code inside a single process to **networking, infrastructure, and operational processes**. To realize the benefits of independent deployment, an organization typically needs:

1. **Per-service build and CI/CD**: automated testing, versioned artifacts, safe migrations, rollback strategies, and staging/canary releases when needed.
2. **Configuration and secret management**: separate config from binaries, grant secrets with least privilege; never hardcode passwords or tokens in source code.
3. **Service discovery/routing**: instances can change addresses; clients need a mechanism to locate or access them through a stable endpoint.
4. **Health checks**: distinguish whether the application is alive versus ready to serve traffic; readiness should not rigidly depend on every external system.
5. **End-to-end monitoring**: observe the entire path of an incoming request across services, not just the CPU of a single container.
6. **Contract governance**: API versioning, contract tests, deprecation policies, and compatibility between producers and consumers.
7. **Incident management**: clear ownership, symptom-based alerts, runbooks, and rollback/degraded-mode mechanisms.

Containers, Kubernetes, service meshes, API gateways, and message brokers **can support** microservices, but they do not define microservices. A system with dozens of containers that still must be deployed all at once may fail to achieve the intended architectural benefits.

### 7.1. Four Categories of Observability Signals

- **Structured logs**: action, outcome, cause, service, and correlation/trace ID; do not log tokens, passwords, or unnecessary sensitive information.
- **Metrics**: request rate, latency, error rate, queue lag, saturation, retry counts, and workflow failure rate.
- **Distributed tracing**: link spans across multiple services to see where requests are slow; propagate trace context across HTTP and messages.
- **Business metrics**: overdue PENDING orders, payments captured without CONFIRMED orders, unreleased stock reservations.

For example: a slow checkout request is not necessarily because Order Service is slow; a trace may reveal Payment Service waiting on an external API. Metrics and traces pinpoint latency, while business metrics detect cases where the system "returns HTTP 200 yet the business process is incomplete."

### 7.2. Resilience: Containing the Domino Effect

When Inventory Service is slow, Order Service must avoid holding threads/connections indefinitely. Common techniques include **timeouts**, **circuit breakers**, **bulkheads**, **rate limiting**, **load shedding**, retries with backoff and jitter, dead-letter queues, and controlled reprocessing.

Special caution is needed: retries easily increase load precisely when the system is weakest. Retrying a side-effecting POST without an idempotency key can create duplicate orders or transactions. A circuit breaker does not replace business error handling; it only decides when to temporarily stop sending requests to a failing dependency.

### 7.3. Inter-Service Security

Beyond authenticating users at the edge, you must establish **service identity**, inter-service authentication and authorization, encrypted connections, input validation, event source verification, and secret management. Never assume the internal network is inherently trustworthy. Tokens/claims should carry minimal necessary scopes and lifetimes; logging must avoid exposing sensitive data.

## 8. How Microservices Differ from Monolith and Modular Monolith

| Criterion | Monolith | Modular Monolith | Microservices |
| --- | --- | --- | --- |
| Deployment unit | Usually one application | One application with clearly separated modules | Multiple services deployable independently |
| Internal communication | In-process function calls | Calls across internal module boundaries | Primarily over network/messages |
| Code boundaries | Can blur without discipline | Explicit contracts and encapsulation between modules | Each service has its own codebase/runtime boundary |
| Data | Usually one database accessed by many parts | May share a database with module-level access separation | Services own their own data |
| Cross-feature transactions | Easier when sharing one database | Convenient within app boundaries | Requires coordinating multiple local transactions |
| Deployment and scaling | Usually whole-application | Usually whole-application | Can selectively scale/deploy needed services |
| Initial operational cost | Usually lower | Usually low to moderate | Usually higher due to distribution |

**A monolith does not equal poor design.** A well-structured, testable monolith with clear modules can be the optimal choice for a long time. A **modular monolith** is especially useful when business logic changes rapidly, the team is small, and per-capability scaling/deployment is not yet needed; clean module boundaries also pave the way for extracting services later.

Microservices shine when an organization genuinely needs release autonomy, scale, and business ownership across multiple teams. However, extracting services must always be weighed against latency, data complexity, operational cost, and team skills.

## 9. When to Choose—and When Not Yet to Choose—Microservices

**Signs worth considering:**

- The system has multiple sufficiently distinct, relatively independent business capabilities, each evolving at a different pace.
- Multiple development teams need to release in parallel, reducing contention on a shared deployment pipeline.
- Some components have vastly different scaling or resource isolation needs from the rest.
- The organization has capabilities in CI/CD, observability, security, incident response, and contract testing.
- The coordination cost of the current architecture exceeds the added cost of distribution.

**Signs to be cautious:**

- A new product whose business model is still shifting rapidly and stable boundaries have not emerged.
- A small team with few operational staff; a well-modularized application meets requirements.
- Business operations require atomicity across multiple parts without an appropriate consistency solution yet.
- Most changes touch all "services" simultaneously, or the system only works when every service is available.
- Observability and automation infrastructure are insufficient, turning every network glitch into a hard-to-diagnose incident.

The deciding question should be: **what specific problem does independent deployment and separated ownership solve, and do those benefits outweigh the costs of distribution?** "Big companies use microservices" or "we want to use Kubernetes" is not an architectural justification on its own.

## 10. Common Pitfalls

1. **Splitting by table/entity**: creating Product Service, ProductImage Service, and ProductPrice Service even though they always change and transact together. The result is excessive network calls and difficulty maintaining consistency.
2. **Splitting too small too early**: coordinating dozens of deployments before product domain boundaries are clear. Measure real independence before extracting.
3. **Sharing a database as an implicit API**: one service changes a schema and breaks several others. Separate ownership and expose explicit contracts.
4. **Chained synchronous calls**: a single API waits on multiple dependencies, increasing latency and cascading failure risk. Consider data aggregation, caches/read models, events, or boundary redesign.
5. **Confusing "independent deployment" with "no compatibility needed"**: breaking API changes cause older consumers to fail. Apply backward compatibility and contract testing.
6. **Ignoring idempotency and duplicate messages**: retries cause double charges or double inventory reservations. Design duplicate handling as a normal case.
7. **Missing tracing/correlation IDs**: failures span multiple services with no way to trace the flow. Invest in observability before the number of services grows significantly.
8. **Building unnecessary complex infrastructure**: adding brokers, meshes, and orchestrators without clear demand. Every component is another system to operate, monitor, and secure.
9. **No service owners**: nobody owns a service from code to production. Establish clear ownership and transparent incident processes.
10. **Assuming asynchronous always means acceptable eventual consistency**: some invariants must still hold immediately within a service, and the user experience must accurately represent state.

## 11. A Practical Approach to Getting Started

Instead of splitting the entire system at once, proceed deliberately in steps:

**Step 1 — Map business capabilities and boundaries.** Analyze use cases, terminology, data ownership, and parts that change together. Identify transactions requiring atomicity and critical request paths.

**Step 2 — Establish clear modules.** Even while everything runs in one application, enforce internal APIs, hide storage details, and test contracts between modules. The goal is reducing coupling before introducing a network boundary.

**Step 3 — Pick an extraction candidate with clear value.** For instance, notification, search, or image processing services often have different scaling/lifecycle needs. Good candidates have clear data ownership and minimal synchronous transactions with the core.

**Step 4 — Set up minimum foundational capabilities.** Have deployment pipelines, health checks, logs/metrics/tracing, secret management, timeouts, versioning, rollback, and incident procedures.

**Step 5 — Extract via stable contracts.** Define APIs/events, data migration strategies, error handling, and idempotency. You can use the *strangler pattern*: gradually shifting flows to the new service rather than rewriting everything at once.

**Step 6 — Measure outcomes and adjust.** Track deployment frequency, time to get changes to production, release failure rate, lead time, latency, cross-service incidents, and operational costs. If extraction still requires coordinated releases, revisit the boundaries.

### Illustrating Code Boundaries with Spring Boot

In a Java/Spring Boot system, two independently running applications could be Order Service and Inventory Service. Order Service defines a business interface while an HTTP adapter executes the call; ordering logic does not directly depend on an HTTP client:

~~~java
public interface InventoryReservationPort {
    ReservationResult reserve(String orderId, List<OrderItem> items);
}
~~~

The implementation might use a REST client, gRPC, or messaging; swapping the adapter should not break Order Service's business rules. On Inventory Service's side, an endpoint receives the request, checks authorization and idempotency, and calls an application service to execute a local transaction.

The takeaway from this example is **separation of concerns and ownership**; adding Spring annotations, a Dockerfile, or a Kubernetes Deployment **does not automatically** turn a design into good microservices. Concrete deployment scale depends on non-functional requirements.

## 12. Checklist Before Extracting a Microservice

Before placing a network boundary across components, you should be able to answer these questions:

- Which **business capability** is the service responsible for, and who owns it?
- What data and invariants belong to the service? Are there places requiring cross-database joins or writes?
- What is the API/event contract? How can it evolve while keeping existing consumers working?
- Which dependencies must be synchronous, and which can be handled asynchronously?
- If a call times out or a message arrives late/duplicated, how does the business behave? Are idempotency and compensation in place?
- What intermediate states are visible to users? What are the SLA/latency and consistency requirements?
- When the service fails, how does the system degrade gracefully without cascading failures?
- Can the team deploy, observe, roll back, and troubleshoot the service independently without coordinating the entire system?

If most answers remain vague, keeping the boundary as an in-process module first is likely safer and more economical.

## 13. Key Terminology

| Term | Meaning |
| --- | --- |
| Service boundary | Boundary of a service's responsibilities and data |
| Bounded context | Scope within which a business model/terminology has consistent meaning |
| API contract | Contract specifying inputs, outputs, error behavior, and compatibility |
| Service discovery | Mechanism for locating endpoints of service instances |
| API Gateway / BFF | Client access layer that can handle routing, auth, or data aggregation |
| Message broker | Component that routes and stores queues/messages between producers and consumers |
| Eventual consistency | Data replicas or views that may diverge temporarily before converging |
| Saga | Sequence of local transactions and compensating actions for a distributed workflow |
| Transactional Outbox | Writing pending events to publish in the same transaction as business changes |
| Idempotency | Handling repeated requests without duplicating business side effects |
| Distributed tracing | Tracking a request across multiple processes/services |
| Distributed monolith | A system distributed at deployment time that remains tightly coupled and hard to release independently |

## 14. Self-Check Questions

1. If a system has 10 Spring Boot applications that share a schema and always deploy together, why does it fall short of microservices goals?
2. Why should an Order service own order status while Inventory owns stock quantities and reservation logic?
3. When Order Service times out calling Payment Service, why can retrying immediately be dangerous? What techniques protect against this?
4. If the "OrderConfirmed" event is published successfully twice, how should Notification Service and Shipping Service handle it?
5. In a new product with three developers, when might a modular monolith fit better than splitting into five services?
6. Name one technical metric and one business metric that help detect a failing order flow even when the API still returns success responses.

## 15. Conclusion

Microservices is an architecture that organizes a system around **business capabilities, data boundaries, and communication contracts** to achieve an **appropriate level of independence** for development, deployment, and scaling. The benefits can be substantial when product and organizational scale require that autonomy. In return, the system must solve distributed challenges: network failures, cross-service observability, data consistency, contract evolution, security, and operational overhead.

Key takeaway: **a good service has clear responsibilities and minimal coupling; having many services does not automatically make a good architecture.** Choose microservices for an identified real-world need, not for container count or technology trends.
