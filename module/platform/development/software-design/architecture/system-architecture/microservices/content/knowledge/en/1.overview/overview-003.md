# Foundational Concepts: Service, Running Instance, Contract, and Boundary

> Topic: **Software Architecture → System Architecture → Microservices**  
> Section: **Overview**

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish a **service** as a logical functional unit from a **running instance** as a process/container executing that service.
- Identify the **contract** a service commits to its consumers, including interface, business semantics, and compatibility rules.
- Determine each service's **boundary** of responsibility, data ownership, and decision authority.
- Read a Microservices diagram without confusing the number of services with the number of running replicas; explain how boundaries impact deployment, scaling, and communication.

## 1. Four Concepts Seen on the Same System

Suppose an e-commerce application needs to manage orders, inventory, and payments:

~~~text
                        HTTP / JSON
Client App     ────────> API Gateway
                              |
                              v
                   [Order Service: logic]
                     |       |       |
                 instance 1  |   instance 3
                         instance 2
                              |
                         order data

                [Inventory Service]   [Payment Service]
                  inventory data         payment data
~~~

The diagram above has **three logical services**: Order, Inventory, and Payment. Order Service has **three running instances** serving the same business capability. Callers invoke Order Service through a **communication contract**. Each service has its own **boundary of responsibility and data**.

| Concept | Core Question | Example |
| --- | --- | --- |
| **Service** | What business capability does the system provide? | Order Service accepts and tracks orders. |
| **Instance** | How many executing copies are currently serving? | Three containers running Order Service. |
| **Contract** | What may external parties call/send/receive, and how should results be interpreted? | `POST /v1/orders` accepts an order creation request; the `OrderPlaced` event announces the order was recorded. |
| **Boundary** | Who owns which business rules, data, and decisions? | Order owns order status; Inventory owns stock quantities and reservation decisions. |

Relationship to remember: **a service can have multiple instances; instances collectively expose the service's contract; the contract is the communication doorway across the boundary**. Each concept answers a different question, so they must not be used interchangeably.

## 2. Service: Functional Unit and Deployment Lifecycle

### 2.1. What Is a Service?

In Microservices architecture, a **service** is a software component with a relatively clear responsibility that implements a business capability or workflow and exposes a defined way for other components to interact with it. Depending on the system, a service can contain source code, business rules, data storage, APIs, and background tasks.

Examples:

- **Catalog Service**: manages product descriptions, names, images, and categorization.
- **Inventory Service**: manages stock, reservations, releases, and rules preventing overselling beyond available quantity.
- **Order Service**: manages the order lifecycle such as Draft, Pending, Confirmed, and Cancelled.
- **Payment Service**: manages payment requests, payment outcomes, and reconciliation.

A service can be built, deployed, monitored, and evolved on a relatively independent lifecycle. **Independent deployability** is a key architectural goal; it does not mean a service has zero dependencies on other systems. Contract changes or cross-service workflows still require coordination.

### 2.2. Size Does Not Define a Microservice

There is no rule saying "every service must have fewer than N lines of code," "every table is a service," or "every endpoint is a service." Good decomposition prioritizes **keeping related business rules close together** and minimizing the need to modify multiple services simultaneously.

For example, splitting `CreateOrderService`, `UpdateOrderService`, and `CancelOrderService` into three services simply because they have three endpoints can scatter order consistency rules. Keeping those operations inside a single Order Service is usually clearer when they jointly manage one order lifecycle.

Conversely, if inventory management has distinct rules, pace of change, and scaling requirements, Inventory Service can be a sensible boundary.

### 2.3. Distinguishing from Similarly Named Concepts

- A **Java class annotated with `@Service`** is a component inside a Spring application, not automatically a microservice.
- A **Kubernetes Service** is a networking object providing an access point and load balancing to Pods; it is not synonymous with a business service.
- **Module, package, library** are ways of organizing code. They may implement part of a service, but their existence alone does not create an independent deployment unit.
- A **Microservice** does not require its own separate Git repository. A monorepo can still contain multiple services built and deployed independently.

## 3. Instance: A Specific Running Execution of a Service

### 3.1. Logical Service vs. Physical Instance

An **instance** is a running execution copy of a service: for example, a JVM process, a container, or a Pod running the application process. A service can run 0, 1, or many instances at the same time.

~~~text
Logical identity: order-service
  ├── instance A: JVM/container on node-1
  ├── instance B: JVM/container on node-2
  └── instance C: JVM/container on node-3
~~~

A, B, and C all run the code implementing Order Service and, in principle, serve the same contract. However, each instance has its own memory, network connections, logs, and lifecycle. Instances can be created, restarted, updated to a new version, or removed from traffic while the logical service identity remains the same.

**One failing instance does not necessarily stop the service** if remaining instances are healthy, routing is updated, and dependencies like databases remain available. Running multiple instances also does not automatically guarantee high availability: they may still share a single point of failure.

### 3.2. Why Run Multiple Instances?

- **Horizontal scaling:** add instances to distribute load when the application and its dependencies support it.
- **Fault tolerance:** route requests away from unhealthy instances.
- **Rolling deployment:** replace groups of instances incrementally to reduce downtime.
- **Resource distribution:** place instances across different machines or failure domains.

For example, Order Service receives 600 requests/second. Scaling from one to three instances can increase processing capacity, though you cannot assume each instance handles exactly 200 requests/second: load distribution, latency, data locks, and database limits all affect the outcome.

### 3.3. Consequences of Replicating Instances

1. **Do not treat one instance's memory as shared state.** If instance A keeps a shopping cart in RAM, a subsequent call routed to instance B may not see it. Persistent or shared state must be stored appropriately, such as in a database, cache, or session store.
2. **Do not hard-code individual instance addresses in business logic.** Clients typically call a service name or gateway; discovery/load balancing selects an available instance.
3. **Handle concurrency carefully.** Two instances receiving simultaneous updates for the same order need consistency controls at the storage or business layer, such as optimistic locking, conditional updates, or idempotency.
4. **Expect an instance to stop at any time.** Health checks, readiness probes, graceful shutdown, and bounded retries help the system adapt during deployments or failures.
5. **Account for overlapping versions during rollout.** Briefly, old and new instance versions may serve concurrently. Contracts and data must tolerate that overlap for safe rollouts.

Being **stateless at the request-handling layer** does not mean a service owns no data; it means the correctness of a request does not depend on the private memory of a specific instance.

## 4. Contract: The Commitment at the Interaction Point

### 4.1. What Does a Contract Include?

A **contract** is the externally observable set of rules that a provider commits to consumers. A contract is not just a URL or method signature; it also includes **business semantics**.

For an HTTP API, a contract typically describes:

- **Endpoints and methods:** such as `POST /v1/orders`, `GET /v1/orders/{id}`.
- **Input data:** schema, data types, required/optional fields, validation constraints.
- **Outputs:** schema, status codes, headers, structured errors.
- **Semantics:** when an order counts as created, whether payment runs immediately, and how duplicate requests are handled.
- **Usage requirements:** authentication, authorization, rate limits, timeouts, retry policies, and published version compatibility guarantees.

Example of part of an order-creation contract:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-42

{
  "customerId": "cus-42",
  "items": [
    { "sku": "book-01", "quantity": 2 }
  ]
}
~~~

A response could be defined as:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord-1001

{
  "orderId": "ord-1001",
  "status": "PENDING",
  "totalAmount": 340000,
  "currency": "VND"
}
~~~

In this **hypothetical contract example**, 201 means the order resource has been created. The `PENDING` status indicates order completion may still be in progress, **not that payment and reservation have already succeeded**. If the system only accepts work asynchronously without creating the resource yet, the contract might choose `202 Accepted` instead of `201`. The exact semantics must be documented clearly and kept consistent.

The `Idempotency-Key` header is a design mechanism for supporting repeated requests, but **merely adding the header does not automatically create idempotency**. The provider must persist and enforce rules for duplicate detection, key expiration, key scope, and returning stored results.

### 4.2. Contracts in Asynchronous Communication

Microservices also communicate via events or queues. When Order Service publishes an event, the contract might look like:

~~~json
{
  "eventId": "evt-9001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-11T10:00:00Z",
  "orderId": "ord-1001",
  "customerId": "cus-42"
}
~~~

The event contract must explain **what `OrderPlaced` means has happened**: was the order saved, confirmed, or fully paid? If an event name does not reflect the exact business milestone, consumers can easily misinterpret it.

Beyond schema, an asynchronous contract should specify where relevant:

- Event identifier, deduplication rules, correlation ID, and tracing propagation.
- Whether ordering is guaranteed, by which partition/key, and what happens when events arrive late.
- Redelivery, dead-letter, retention, and replay policies, depending on the actual broker and configuration.
- How schemas evolve when producers and consumers deploy at different times.

Do not assume a messaging system guarantees **exactly-once** execution across all side effects. In many implementations, consumers must tolerate safe reprocessing because messages can be redelivered.

### 4.3. Contract vs. Implementation

Consumers should depend on the **public contract**, not on the provider's table structures, internal classes, Pod names, or algorithms. Order Service should be able to refactor from one table to multiple tables, or optimize queries, without requiring consumer changes as long as the contract holds.

Conversely, renaming an active JSON field, changing how a status is interpreted, turning business errors into HTTP 200 successes, or altering retry rules can break the contract even though the code compiles.

Contracts should be documented with suitable specifications/schemas, such as OpenAPI for HTTP or AsyncAPI/schemas for events. **Consumer-driven contract tests** and integration tests help catch breaking changes, though tests do not replace agreeing on business semantics.

### 4.4. Evolving a Contract

Common ways to preserve compatibility:

1. Add optional fields with clear defaults/behavior when existing consumers are built to ignore unknown fields.
2. Do not remove, rename, or change the meaning of fields consumers still rely on without a migration plan.
3. Evolve incrementally via **expand → migrate → contract**: expand the API/schema, migrate consumers, and only then remove the old interface.
4. Use versioning when an incompatible change is truly necessary; a new version does not automatically migrate consumers.
5. Test with mixed producer/consumer versions running concurrently during rollouts.

## 5. Boundary: Limits of Ownership and Responsibility

### 5.1. Business Boundary

A **boundary** defines what a service is responsible for and what lies outside it. It keeps closely related rules together while reducing the need for components to know each other's internals.

Example in an e-commerce system:

| Service | Owned Decisions and Data | What It Should Not Decide on Another Service's Behalf |
| --- | --- | --- |
| Order | Order creation, order status and history, cancellation conditions | Directly modifying stock quantities in Inventory's tables |
| Inventory | Available stock, reserving/releasing stock, preventing overselling | Directly changing Order's payment status |
| Payment | Payment transactions, gateway outcomes, reconciliation | Directly modifying order total amounts and line items |

The data owner is the service **authorized to enforce rules and write changes**. This does not strictly require each service to have a separate physical database server. However, to preserve the boundary, other services should not directly write to the owner's internal tables/schemas; data should be shared through contracts or read replicas with explicit synchronization mechanisms.

### 5.2. Boundaries Have Multiple Dimensions

- **Business boundary:** which rules and decisions change together?
- **Data boundary:** which service is the source of truth for each entity/state? Who may write?
- **Communication boundary:** what information is exposed externally? What stays hidden internally?
- **Deployment boundary:** which components can be released, rolled back, and scaled independently?
- **Operational ownership boundary:** which team owns metrics, alerts, incident investigation, and remediation?

These dimensions are related yet do not coincide completely. For instance, two services running in the same cluster still have distinct business boundaries. Using two containers does not prove they have well-chosen business boundaries.

In Domain-Driven Design, a **bounded context** is a scope within which a domain model and terminology have consistent meaning. It is a useful tool for identifying microservice boundaries, though there is no strict rule that "one bounded context always equals exactly one service." The choice also depends on team structure, load, lifecycle, and operational cost.

### 5.3. Boundaries Determine Communication Style

An operation **inside** a boundary can use local function calls and a local transaction. An operation **crossing** a boundary typically requires APIs or events, handling network latency/failures, authorization checks, and cross-owner consistency mechanisms.

For example, Order wanting to reserve stock:

~~~text
Order Service                           Inventory Service
     |                                          |
     |---- ReserveStock(orderId, items) ------> |
     |                                          | check stock,
     |                                          | write reservation
     | <--- Reserved / Rejected ----------------|
     |                                          |
   update order status in Order data
~~~

Inventory Service decides whether sufficient stock exists. Order Service must not execute a SQL statement to decrement inventory directly. If Order has recorded the order and Inventory rejects the reservation, the system needs pre-designed failure states and handling; you cannot assume Order's database transaction automatically covers Inventory.

### 5.4. Signals of Poorly Drawn Boundaries

- A small business change consistently forces deploying multiple services together.
- Two services write to the same table, creating hidden schema coupling.
- Service A must understand Service B's internal classes, intermediate states, or algorithms to do its job.
- Services repeatedly make long synchronous call chains, turning one request into many failure points.
- Consistency rules for a single entity are scattered so broadly that nobody has final decision authority.
- Splitting services purely along technical layers such as "controller service" and "repository service" when business capabilities have no corresponding boundary.

Not every inter-service call signals bad design. What matters is **degree of coupling, clarity of ownership, and evolvability**.

## 6. Putting All Four Concepts Together in an Order Flow

Suppose a user clicks **Place Order**:

1. The application sends `POST /v1/orders` according to the **contract** published by Order Service.
2. The gateway or discovery mechanism selects a healthy Order **instance**. The instance receiving the request is not a separate service.
3. **Order Service** validates order data and persists initial state in the data store it owns.
4. To reserve stock, Order calls Inventory Service's **contract**. Inventory checks and updates stock within its own **boundary**.
5. If payment is needed, Order initiates the flow through Payment Service's contract. Payment owns transaction outcomes and related responses/events.
6. Order updates order status based on received outcomes and Order's rules. Steps may occur asynchronously; intermediate states must be communicated clearly to users.
7. Later when traffic grows, Order can scale from 2 to 5 **instances** without becoming 5 services or changing its contract when designed properly.

A workflow crossing multiple boundaries **has no shared ACID transaction by default**. The architecture can use workflow state, events, timeouts, controlled retries, and compensating actions (compensation/saga) when needed. For instance, if stock is reserved but payment fails, the workflow can issue a release-reservation command; conditions and handling for cases where compensation itself fails must also be defined.

Quick check table for the example:

| Element | Answer |
| --- | --- |
| What are the services? | Order, Inventory, Payment: three business capabilities. |
| What are the instances? | The processes/containers running each service; counts vary with load. |
| Where are the contracts? | Order creation API, stock reservation API, payment API, and published events/schemas. |
| Where are the boundaries? | At ownership of decisions and data for orders, stock, and payments; API/event calls cross boundaries. |

## 7. Impact on Design and Operations

### 7.1. Reliability and Partial Failures

In a single process, a function call can fail, but there is no network hop. Across services, each call introduces timeout, connection drop, late response, or unavailable peer risks.

Mechanisms such as **timeouts, bounded retries, backoff, circuit breakers, and bulkheads** can help depending on the flow. Retries are only safe when semantics and idempotency are understood; blindly retrying a create-payment command can trigger duplicate side effects.

Define failure states from a business perspective: "order awaiting payment," "reservation expired," or "request cancelled" are clearer than hiding everything behind a generic 500 error.

### 7.2. Observability and Tracing

A single request can traverse multiple services and multiple instances. Therefore you should have:

- **Correlation/trace IDs** propagated across calls and messages where possible.
- Logs containing service name, instance, version, request ID, and relevant context without leaking sensitive data.
- Metrics for error rate, latency, throughput, and resource state per service.
- Distributed tracing to show time spent at each hop, especially when workflows are slow or time out.

Service-level metrics evaluate logical responsibility; instance-level metrics pinpoint a misbehaving replica. They serve two different purposes.

### 7.3. Security and Access Control

Service boundaries are also where you must decide **who is allowed to invoke which operation**. Gateway authentication at the edge does not imply internal calls are inherently trustworthy. Depending on the environment, enforce inter-service authentication/authorization, least-privilege data access, and audit logging.

Contracts should document authorization requirements meaningful to consumers, while secrets such as keys, passwords, and internal tokens must never be exposed in examples or shared documentation.

### 7.4. Cost of Distribution

Microservices can enable teams to develop and deploy independently, at the cost of network latency, distributed monitoring, contract versioning, eventual data consistency, and more complex operational infrastructure.

A **modular monolith** with explicit business modules/boundaries can be an appropriate starting point. Once concrete drivers such as independent deployment or scaling arise, individual boundaries can be extracted into services. Having more containers does not by itself make a system better.

## 8. Common Misconceptions

**Misconception 1 — "Three Order Pods mean three microservices."**  
False. Those are three instances of one logical Order Service. Increasing replicas only changes the running copy count unless the design actually alters capabilities and contracts.

**Misconception 2 — "A contract is just the endpoint URL."**  
Incomplete. Consumers need to understand formats, status codes, errors, success semantics, retry conditions, and compatibility. Changing a field's meaning under the same URL still breaks the contract.

**Misconception 3 — "Every microservice must have its own database server."**  
Not required at the physical server level. What must be clarified is **data ownership and controlled write paths**. Sharing a schema with cross-service writes commonly couples services tightly.

**Misconception 4 — "Once boundaries are separated, consistency is no longer needed."**  
False. Business invariants still must be protected; only the mechanism for maintaining consistency changes. Inside a service you can use local transactions; across services you need explicit workflows and error policies.

**Misconception 5 — "Anything inside a service can change without consumers noticing."**  
True only for internal details that do not alter the observable contract. Changing schemas, behavior, or guarantees can impact consumers.

**Misconception 6 — "Running many instances automatically solves all load problems."**  
No. Databases, message brokers, downstream services, write locks, and hot keys can still become bottlenecks; measure each tier.

**Misconception 7 — "Service A calls service B, so both should share the same model and tables."**  
No. A should use B's published contract. Each side maintains an internal model suited to its responsibilities; mapping is part of integration.

## 9. Reasoning Exercises

**Scenario A.** An application has 4 Pods running the same `order-service` artifact, all serving `POST /v1/orders`; separately, Order and Inventory maintain their own data.  
**Identify:** How many services are described, how many Order instances exist, what is the contract, and where is the boundary?

**Suggested Answer:** At least two logical services are mentioned (Order, Inventory). Order has four instances. `POST /v1/orders` is one endpoint in Order's contract, though schemas and semantics are needed for a complete contract. The boundary sits at ownership of orders versus inventory.

**Scenario B.** A development team adds an optional `deliveryNote` field to the order-creation response; existing consumers ignore unknown fields.  
**Question:** Can this change be compatible? When might it not be?

**Suggested Answer:** It can be compatible if the contract permits extensible fields and consumers genuinely ignore unknown fields. It can still break if a consumer validates against a strict closed schema, if an existing field's meaning changed, or if related workflow rules changed. Verify with appropriate contract/integration tests.

**Scenario C.** Order Service wants to decrement the `available_quantity` column directly in Inventory's database to save one API call.  
**Question:** What does this save, and what risks does it introduce?

**Suggested Answer:** It may save one immediate network hop, but it couples Order to Inventory's schema and bypasses Inventory's reservation authority. Stock validation, concurrency control, and auditing are easily bypassed; both services must coordinate data changes, forfeiting part of the boundary's value.

## 10. Takeaways

- **Service** answers: *Which business capability is being provided, and who is accountable?*
- **Instance** answers: *Which processes/containers are currently executing that capability?*
- **Contract** answers: *How can external parties interact, and what behavior can they rely on?*
- **Boundary** answers: *Which data, rules, and decisions stay inside, and which interaction points go outside?*

When analyzing a Microservices diagram, start by **counting services by business responsibility**, then determine the **instance count for each service**, read the **contracts connecting services**, and finally inspect **data/rule ownership at each boundary**. These four questions form the foundation for upcoming topics such as service discovery, API Gateways, synchronous/asynchronous communication, consistency, scaling, and resilience.
