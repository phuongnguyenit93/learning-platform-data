# Decomposing by Business Capability Instead of Technical Layers

## 1. Lesson Objectives

When designing microservices, the first important question is not "how many repositories should we split the code into?" but **"which business capability is each part of the system responsible for executing?"**. A system with many processes and many APIs does not necessarily have good service boundaries. If a small business change still requires editing, testing, and releasing multiple services simultaneously, the system may have become a *distributed monolith*.

After this lesson, the reader will be able to:

- Distinguish decomposition by technical layer from decomposition by *business capability*.
- Understand the relationship between business capability, subdomain, bounded context, and microservice candidates.
- Sketch a business capability map from real-world workflows.
- Define boundaries for data, behavior, team responsibility, and communication contracts.
- Recognize signs of a boundary that causes high coupling and how to experiment with and adjust boundaries before splitting the system.

**Core principle:** a service should own a cohesive group of business responsibilities with relatively independent reasons to change, along with the rules and data needed to fulfill that responsibility.

## 2. Two Very Different Ways to Divide a System

### 2.1. Decomposition by Technical Layer: Horizontal Slicing

Suppose there is an e-commerce application with ordering, payment, and product management features.

A common misguided way to split is creating services based on the existing code structure:

```text
Web/Mobile App
        |
        v
+------------------------+
| Controller/API Service |
+------------------------+
        |
        v
+------------------------+
| Business Logic Service |
+------------------------+
        |
        v
+------------------------+
| Data Access Service    |
+------------------------+
        |
        v
    Shared Database
```

Here, network boundaries run along the presentation, business logic, and data access layers. To complete any task, a request typically has to pass through all three services. Adding the rule "do not allow placing an order exceeding available inventory" may force modifications to the API, logic layer, and data layer across three different systems. The components may have separate repositories and pipelines, yet **lack the ability to make business changes independently**.

Common consequences:

- A single business flow generates multiple sequential network calls, increasing latency and points of failure.
- Each service becomes a shared dependency for multiple business domains; modifying one layer can affect a wide range of features.
- Teams struggle to determine who owns the end-to-end behavior of "successful order placement".
- Schema or technical contract changes ripple across multiple services.
- When a shared layer fails, most of the system loses the ability to serve requests.
- Separating processes increases distributed overhead without creating corresponding autonomy.

**Important note:** controllers, application services, domain models, and repositories remain useful layers **inside** a service. The problem lies in turning each technical layer into a microservice shared across multiple business domains.

### 2.2. Decomposition by Business Capability: Vertical Slicing

Another design groups behavior, data, and responsibility according to the functions the business must perform:

```text
                   Web / Mobile
                        |
                   API Gateway/BFF
                        |
        +---------------+---------------+
        |               |               |
        v               v               v
+---------------+ +---------------+ +---------------+
| Catalog       | | Order         | | Payment       |
| - API         | | - API         | | - API         |
| - Rules       | | - Rules       | | - Rules       |
| - Data access | | - Data access | | - Data access |
| - Own data    | | - Own data    | | - Own data    |
+---------------+ +---------------+ +---------------+
        |                |                 |
        +---------- contract/API/event ---+
```

Each block focuses on a capability such as catalog management, order lifecycle, or payment processing. Inside each block, layered architecture, Clean Architecture, or Hexagonal Architecture can still be applied. The difference is that **deployment and ownership boundaries run around business capabilities**, rather than horizontally across code layers.

Decomposing by capability does not eliminate coordination between services. An order still needs product, inventory, and payment information. The goal is to keep **most changes and core rules of each domain within a clear boundary**, while cross-boundary communication is deliberately designed, measured, and managed.

## 3. What Is a Business Capability?

A *business capability* describes **what the business needs to be able to do** to create or support value. It is relatively stable compared to team names, technologies, and organizational charts.

Examples in e-commerce:

| Business capability | Question it answers | Typically related rules/data |
|---|---|---|
| Catalog management | Which products can be showcased and sold? | Descriptions, categorization, visibility status |
| Pricing and promotions | What selling price applies to an item in a specific context? | Price lists, validity periods, promotion conditions |
| Inventory management | How much stock can be committed and for whom is it held? | Available quantity, reservations, reservation releases |
| Order management | What state is a purchase request currently in? | Line items, statuses, cancellation policies, history |
| Payment collection and refunds | How are monetary transactions authorized, captured, and refunded? | Transaction status, idempotency, reconciliation |
| Fulfillment | Which orders need packing, shipping, and handover? | Fulfillment orders, packages, tracking |
| Customer support | How are support requests received and resolved? | Cases, SLAs, resolution outcomes |

This is a **candidate map**, not a default recommendation to create exactly seven services. A small organization can combine multiple capabilities into one deployable; a large system can split a capability into multiple bounded contexts due to differing models or operational needs.

Avoid using "Java", "REST", "database", "caching", "controller", or "repository" as business capability names: those are technologies or mechanisms for building the system. Conversely, supporting capabilities such as identity management, search, or notification delivery *may* warrant separate services if they own clear rules, SLAs, and lifecycles; do not automatically classify all of them as independent business services.

## 4. Distinguishing Capability, Subdomain, Bounded Context, and Microservice

These concepts are related but not identical:

| Concept | Meaning | Example |
|---|---|---|
| **Business capability** | What the business needs to be able to do | Payment processing |
| **Subdomain** | A part of the business problem space with its own knowledge and rules | Payment capture, refunds, reconciliation |
| **Bounded context** | A boundary within which a consistent model, language, and set of rules apply | Payment Context with a well-defined Payment/Refund/Settlement model |
| **Microservice** | A software unit with a contract, operational responsibility, and independent deployability | Payment Service deploying and storing data belonging to Payment Context |
| **Team ownership** | The team responsible for decisions, operations, and quality of a boundary | The Payments team manages Payment Service |

One capability can encompass multiple subdomains; one bounded context can implement one or part of a capability; one microservice can cover one bounded context or a smaller scope when there is a clear reason. The relationship is **not required to be 1:1**.

For example, "order" in the Order Context is a purchase commitment and order lifecycle; "order" in the Shipping Context may simply be a delivery request with a destination address and reference ID. Just because both contexts use the word *Order* does not force them to access the same table or share a single `Order` class. Each context owns the interpretation needed for its responsibility.

**Strong evidence for a bounded context** is a boundary of language and rules: domain experts in two areas define a concept differently, change at different cadences, or need to protect distinct data invariants. Having two different tables or two different packages is not enough to prove two contexts are needed.

## 5. How to Find Boundaries from Business Operations

### Step 1 — Choose a Value-Creating Journey

Start with a user flow or business task, for example:

- Customer searches for products and views prices.
- Customer creates an order and reserves stock.
- Customer pays and receives confirmation.
- Warehouse staff packs and ships the order.
- Customer requests cancellation, refund, or return.

Describe **who acts, the goal, starting conditions, outcomes, and failure cases**. Avoid starting with a list of classes, endpoints, or database tables.

### Step 2 — Identify Business Behaviors and Decisions

For each journey, ask:

- Which rule decides whether a request is accepted or rejected?
- Who is the final source of truth for a given state?
- What changes when business policies change?
- Which data must be updated consistently within a single transaction?
- Which other systems need to know the result, without needing to own it?

For example, "do not sell beyond available inventory" belongs to inventory management; "until which stage an order may be cancelled" belongs to order management; "do not record a payment capture twice for the same request" belongs to payment processing.

### Step 3 — Map Capabilities

Sketch capabilities at a high level first, then break them down if there are genuine differences in rules, data, ownership, or rate of change. Use business-meaningful names: `OrderManagement`, `InventoryManagement`, `PaymentProcessing`. Avoid `ControllerService`, `DatabaseService`, `CommonBusinessService`.

The map should distinguish **core capabilities** that create competitive differentiation, **supporting capabilities**, and **generic capabilities**. This classification helps decide where to invest in custom logic and where existing platforms or off-the-shelf products can be used.

### Step 4 — Run a Business Event Workshop

You can run *event storming* with the product owner, operators, and engineers to uncover the sequence:

```text
[Customer places order]
      ↓ command
(Create order)
      ↓ business event
<OrderPlaced>
      ↓ policy
(Check/reserve inventory)
      ↓ event
<InventoryReserved> or <InventoryReservationFailed>
      ↓ ...
```

Past-tense events such as "OrderPlaced" and "PaymentAuthorized" represent facts that have already happened. Commands such as "Create order" and "Reserve inventory" are requests for action, which can be rejected. This distinction is useful when designing contracts between domains.

Pay attention to areas where **distinct terminology, rules, owners, and invariants** emerge. Those are clues for finding bounded contexts; there is no need yet to turn every event, processing step, or aggregate into a service.

### Step 5 — Check Cohesion and Coupling

Group behaviors that typically need to change together (*high cohesion*), and consider separating groups that can evolve independently (*low coupling*). Gather evidence from real work: tickets, commit history, synchronized releases, contract-change bugs, and waiting times on other teams.

For example, if 80% of discount policy changes always require updating both `PromotionService` and `PricingService`, investigate whether the two parts belong to the same capability or whether the contract is poorly designed. Do not automatically merge them: the problem might lie in duplicated logic or the lack of a unified pricing model.

### Step 6 — Decide Data Consistency Boundaries

Rules that must hold **immediately within a single transaction** should be kept close together in terms of ownership and data. Do not split two operations that share the same invariant simply because they use two tables.

For example, "prevent a payment capture transaction from being recorded twice" should be enforced within Payment using an idempotency key and appropriate transactions; do not rely on synchronous calls across three services to uphold that invariant. Cross-domain workflows such as ordering → inventory reservation → payment are typically modeled using process states and coordination mechanisms, rather than expecting an ACID database transaction to span every service.

### Step 7 — Assess Operational Readiness

A sound business boundary might still **not yet be ready to be deployed as a microservice** if the organization lacks monitoring, deployment automation, contract management, or clear team ownership. Starting with isolated modules inside a modular monolith is a reasonable step to validate the model.

## 6. Comparative Example: Changing the Refund Policy

New requirement: "Allow partial refunds for eligible orders, while updating the order status and sending a notification."

**If sliced by technical layer:**

1. `ApiService` must add an endpoint.
2. `BusinessLogicService` must add refund calculation conditions.
3. `DatabaseService` must add queries/updates.
4. It may also be necessary to synchronize a shared schema and release all three components.

Business responsibility is spread horizontally; it is hard to tell whether a bug originates from rules, contracts, or data access.

**If sliced by capability:**

1. `Order` determines the order status and business eligibility to request a refund, and can emit a refund request via a formal contract.
2. `Payment` owns the refund behavior, interacting with the payment gateway, refund status, idempotency, and reconciliation.
3. `Order` records the refund outcome into the appropriate order state after receiving a reliable result.
4. `Notification` only consumes the published event and sends the notification, without deciding the refund amount itself.

Deep changes in gateway handling may only require releasing Payment; changes to cancellation/refund eligibility rules can stay focused in Order or a clearly defined policy context. Contracts between domains can still evolve, but dependencies are **deliberately designed and clearly owned**.

Do not start by assuming every refund-related rule must live in Payment. The rule "is the order eligible for a refund?" and "how is the refund transfer executed?" may belong to different contexts. Decide based on domain expert language and invariant ownership.

## 7. Which Capability Owns Which Data?

Data ownership is a crucial boundary test.

A typical design:

| Context | Data owned | What should other contexts do if they need the info? |
|---|---|---|
| Catalog | Products, descriptions, categories | Call public API or maintain a read-only copy updated by events |
| Order | Orders, line items, statuses, order history | Call Order API or consume `OrderPlaced`, `OrderCancelled` |
| Inventory | Available stock, reservations | Call reserve/release contract or consume `InventoryReserved` |
| Payment | Payment attempts, authorizations, refunds | Receive result events and use reference IDs; do not read Payment tables directly |
| Fulfillment | Warehouse work orders, waybills | Consume confirmed order state via contract |

**Principle:** a service owns its schema and data-write rules; other services must not write directly to tables it owns. Sharing the same database infrastructure during a transition phase is possible, provided logical ownership, credentials/access controls, and a clear decoupling plan are maintained. "Database per service" is a goal about **ownership and isolation**, not necessarily an immediate mandate to run every service on a separate physical database host.

Avoid creating a `SharedDataService` serving generic CRUD across all domains: it easily recreates a centralized data layer and forces all features to depend on a shared technical contract.

When cross-domain reporting is needed, consider read models/projections updated from events, API composition with bounded call counts, or an analytical data store. Make update latency and consistency behavior explicit for each option. Never secretly run direct SQL JOINs across schemas owned by other services.

## 8. How Does an Order Flow Cross Multiple Capabilities?

Splitting by capability **does not mean** a user journey must belong to a single service. A commercial transaction may require multiple capabilities working together:

```text
Customer
   |
   v
Order: create PENDING order
   |
   v
Inventory: request stock reservation
   | success / failure
   v
Payment: request payment authorization
   | success / failure
   v
Order: CONFIRMED or CANCELED
   |
   v
Notification: notify outcome
```

This is a simplified flow to explain boundaries. In practice, you must determine the business-appropriate ordering (reserve stock before or after authorization), timeouts, reservation expiration, cancellation/refund flows, and failure modes at every step.

One implementation approach is a *saga*: each service executes its local transaction; when a later step fails, the process runs appropriate compensating actions (for example, releasing the reservation, voiding the authorization). You can use **orchestration**, where a coordinator manages the state of the whole flow, or **choreography**, where contexts react to events. Neither automatically guarantees absolute consistency; clear policies are required for in-flight states and recoverable errors.

Minimum technical requirements to account for:

- **Idempotency:** processing the same command/event repeatedly causes no duplicate business effects (such as charging twice).
- **Bounded retries and timeouts:** safe retries with backoff; distinguish transient errors from permanent business errors.
- **Reliable event publishing:** consider transactional outbox to avoid committing to the database while failing to publish the event.
- **Inbox/deduplication:** consumers handle duplicate events resulting from at-least-once delivery.
- **Correlation/tracing:** propagate a correlation ID to trace the entire workflow.
- **State reconciliation:** ability to reconcile stuck transactions across contexts.

An illustrative event contract:

```json
{
  "eventId": "evt-2026-000184",
  "eventType": "PaymentAuthorized",
  "schemaVersion": 1,
  "occurredAt": "2026-11-11T10:00:00Z",
  "correlationId": "checkout-abc123",
  "payload": {
    "orderId": "ord-981",
    "paymentId": "pay-407",
    "amount": 125000,
    "currency": "VND"
  }
}
```

This is **example data**, not a mandatory schema. `eventId` supports deduplication, `correlationId` supports flow observability, and `schemaVersion` helps manage compatibility. Publish only the data required by the contract; avoid sending entire entities or sensitive data that does not serve consumers.

## 9. When to Split into Two Microservices vs. Keep Within One Boundary?

To avoid "one microservice per table", evaluate these signals:

| Signal | Favors keeping within one boundary | Favors considering a split |
|---|---|---|
| Rules and invariants | Multiple operations need an immediate transaction | Separate rules, exchanging only well-defined outcomes |
| Change history | Frequently edited and released together for the same policy | Genuine need for independent change/release |
| Language model | Unified terminology and meaning | Same term means different things, conflicting rules |
| Ownership | One team owns everything with no need to split | Separate team/domain owner with clear operational responsibility |
| Performance and load | Similar load across parts, very frequent interaction | One part has vastly different load or isolation requirements |
| Data interaction | Many cross-boundary JOINs and transactions | Communication via small contracts, low synchronization needs |
| Operations | Limited monitoring/release/incident capabilities | Adequate automation, observability, and on-call readiness |

Do not score mechanically by counting checkmarks. Data consistency rules, regulatory requirements, network overhead, or production support capacity can outweigh the benefit of independent releases.

**Service granularity** is a decision that must be tuned empirically. Too large a service can hinder autonomy; too small creates dense communication, numerous contracts, and cross-domain incidents. A good boundary fits current rules, lifecycles, and operational capabilities.

## 10. Quantifying Cohesion and Coupling

Decomposing by business capability is not just about pretty diagrams. You can collect metrics over several change cycles:

**Change coupling.** Over a hypothetical 90-day period, how many business requests forced simultaneous edits to both Order and Payment? Distinguish "a single large cross-cutting feature" from "a minor rule tweak forcing contract edits in multiple places". A persistently high rate of simultaneous changes signals a need to examine boundaries.

**Deployment coupling.** How often must one service wait for another service to release a matching version? The goal of independent deployment erodes when every release requires multi-team synchronization.

**Runtime coupling.** Count synchronous calls, fan-out, dependency cycles, timeouts, and p95/p99 latency for a journey. If each request triggers dozens of inter-service calls for a single task, reconsider where behavior resides or build a read model.

**Data coupling.** Look for cross-schema SQL JOINs, cross-service writes, direct table reads, distributed transactions, and copied fields lacking a clear owner.

**Incident coupling.** When one service fails, how many other capabilities stop working? Check deadlines, circuit breakers, bulkheads, fallbacks, and graceful degradation.

**Team coupling.** How many teams must meet or approve changes to complete a modification within a capability? Unclear ownership undermines technical boundaries.

Hypothetical example: after extracting Payment, Payment lead time dropped from 6 days to 2 days, but checkout p95 latency rose from 500 ms to 1,600 ms and 30% of transactions incurred retries. This is a trade-off result; contracts, synchronous communication, consistency, and cost must be reviewed before declaring the split a success. Never use microservice count as an outcome KPI.

## 11. Safe Decomposition Roadmap from a Monolith

You do not need to split the entire system at once. A roadmap can proceed as follows:

### Phase A — Establish Boundaries in Code

Within the monolith, create distinct business modules such as `catalog`, `orders`, `inventory`, and `payments`, each with a clear internal API and rules forbidding direct access to another module's private packages or database tables. Keep transactions requiring consistency within appropriate scopes.

Diagram:

```text
Monolith deployable
├── Catalog module
├── Order module
├── Inventory module
└── Payment module
    ├── Application
    ├── Domain
    └── Infrastructure
```

This is a **modular monolith**: decomposition at the source code and model organization level without paying the full networking cost yet. You can measure module dependencies and change independence before deciding to separate processes.

### Phase B — Define Contracts and Ownership

Specify allowed APIs/commands/events, the owning system for each dataset, consistency guarantees, contract versioning, and error-handling strategies. For data still residing in a shared schema, gradually eliminate cross-access and replace it with public in-code interfaces first.

### Phase C — Pick One Capability for a Pilot Extraction

Prioritize a capability with a clear boundary, controllable blast radius, measurable operational benefit, clear owner, and rollback path. Relatively independent functions can be easier to pilot than a monetary workflow with complex invariants. However, do not pick something "easy to split" if it completely fails to test the value hypothesis.

You can apply the *Strangler Fig Pattern*: gradually route a subset of requests through a router/gateway to the new system while keeping the old path during transition. Data synchronization must designate a clear source of truth; avoid **uncoordinated dual writes** that cause old and new data to diverge when one write fails.

### Phase D — Measure, Expand, or Stop

Compare before/after under equivalent conditions: lead time, deployment independence, transaction p95, error rate, incidents, cost, and coordination effort. If splitting the service does not improve the identified problem or destabilizes the system, you can retain the modular monolith and adjust boundaries.

### Phase E — Iterate Selectively

Once the first boundary runs reliably, update the capability map and proceed to the next candidate. Avoid assuming every internal module must eventually become a microservice.

## 12. Common Mistakes

**One service per entity or table.** `ProductService`, `ProductPriceService`, and `ProductTagService` might be valid in special contexts, but if most use cases must modify/read all of them to work with a single meaningful object, granularity is likely too fine.

**Using team names or org charts as the domain map.** Department structures can change frequently; capabilities should be grounded in business responsibilities. Team ownership still matters, but should be clarified after understanding the domain.

**Treating CRUD as a business capability.** A service that "creates/updates/deletes records" reveals nothing about which rules it protects. Service and API names should reflect behaviors such as `reserveStock`, `authorizePayment`, and `cancelOrder` when they are genuinely business commands.

**Services sharing and mutating the same database.** Splitting APIs while keeping all tables and transactions shared blurs ownership and turns schemas into informal contracts. Define a source of truth and eliminate direct access.

**Using one shared data model for all contexts.** A shared library containing all domain entities propagates internal changes everywhere. Share only truly stable, versioned components that do not usurp model ownership from other domains.

**Splitting for scalability without measuring load.** The bottleneck might lie in an index, cache, query, or pipeline rather than deployment boundaries. Microservices do not automatically make requests faster.

**Making all communication synchronous.** A call chain from Order → Inventory → Payment → Notification introduces latency and cascading failures. Choose synchronous when an immediate result is required; choose events/asynchronous when the process allows it and state handling is explicitly designed.

**Overusing events.** Not every field update is a business event worth publishing. Publish events with business meaning, defining producers, consumers, duplicate handling, and schema evolution.

**Splitting before understanding failure rules.** Failures, timeouts, compensations, and reconciliations are the hardest test of cross-domain boundaries. Model them early, especially for payments and inventory.

## 13. Capability Boundary Design Checklist

- [ ] Boundary names describe business behaviors/capabilities, not just technical layers or CRUD.
- [ ] Both business and technical owners are assigned for this boundary.
- [ ] A consistent model, terminology, and set of rules exist within the bounded context.
- [ ] It is clear which data belongs to the boundary's ownership and how other systems may access it.
- [ ] Critical invariants can be protected without relying on arbitrary distributed transactions.
- [ ] Cross-boundary contracts carry business meaning, versioning, and error policies.
- [ ] Code-change, deployment, runtime, data, and organizational coupling have been evaluated.
- [ ] Deployable size matches operational needs and readiness rather than chasing service count.
- [ ] There is a validation path from a modular monolith, with metrics and a rollback strategy upon extraction.
- [ ] Cross-domain flows define idempotency, tracing, timeouts, and failure states explicitly.

## 14. Practice Exercise

An appointment booking platform currently runs as a monolith with tables `Patient`, `Doctor`, `Appointment`, `Invoice`, and `Notification`. A team proposes splitting it into five microservices corresponding to the five tables. The system must handle the following tasks:

1. Patients search for available slots and book appointments.
2. Clinics change a doctor's working hours; affected appointments must be handled.
3. Patients pay for or cancel appointments, which may trigger refunds.
4. Staff send appointment reminders and track patient no-shows.

Requirements:

- List possible **business capabilities** and explain why they do not necessarily match the five tables.
- Propose a conceptual bounded context map, indicating the owner of the rule "do not book two people into the same time slot".
- Pick one use case with an **invariant requiring immediate consistency**, and one workflow that can coordinate **asynchronously**.
- Sketch an API or event between at least two contexts, specifying how retries and idempotency are handled.
- Give two reasons to **keep a modular monolith** first, and practical conditions under which extracting one context into a microservice becomes worthwhile.
- Propose at least three before/after measurements to verify whether the boundary reduces coupling and improves value.

There is no single right answer: prioritize decisions grounded in business rules, data, load, and organization. Do not judge a design solely by how many services it has.

## 15. Key Takeaways

- **Business boundaries** group behaviors, rules, and data with shared meaning; **technical layers** organize implementation inside that boundary.
- Business capability, subdomain, bounded context, and microservice are related but neither synonymous nor required to map 1:1.
- Choose boundaries based on cohesion, change independence, data consistency, and operational capability.
- Business flows can traverse multiple services, but each service must have clear ownership and meaningful contracts; cross-boundary steps must design for states, failures, and compensation.
- A modular monolith is a useful proving ground to validate boundaries before taking on distributed complexity.

**The goal of decomposition is to reduce unnecessary coupling between business changes, not to maximize the number of services created.**
