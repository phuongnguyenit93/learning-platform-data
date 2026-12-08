# Subdomains and Bounded Contexts

> In microservices architecture, the most important decomposition step is **defining business responsibilities and model boundaries** before deciding how many applications, APIs, databases, or containers will exist. **Subdomains** answer "what problems does the business have?"; **bounded contexts** answer "which business model and language hold within which scope?". The two concepts are closely related but not identical.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish domain, subdomain, bounded context, ubiquitous language, aggregate, and microservice.
2. Classify **core**, **supporting**, and **generic subdomains** according to strategic value in a specific business context.
3. Analyze terminology, rules, data, and processes to identify context boundaries instead of slicing by controllers or tables.
4. Draw a context map, identify relationships between bounded contexts, and choose appropriate integration styles.
5. Design data ownership scopes, exchange contracts, cross-boundary business flows, and Spring Boot implementation steps.
6. Explain when a bounded context should become a microservice and when it should remain inside a modular monolith.

## 2. From Business Domain to Subdomains

### 2.1. What Is a Domain?

A **domain** is the sphere of activity and the set of problems the software needs to support—for example, e-commerce, insurance, banking, or hospital management. A domain encompasses business goals, policies, concepts, decisions, and processes, not merely entities or database tables.

For a retail platform, stating "build an e-commerce system" is still too broad to design services. You must go further: catalog management, pricing, promotions, inventory, ordering, payments, shipping, customer support, and reporting carry very different responsibilities.

### 2.2. What Is a Subdomain?

A **subdomain** is a part of a domain focused on a relatively cohesive group of problems and business capabilities. A subdomain is discovered from **real-world business activities**; it exists in business analysis even before deciding how many services the software will be split into.

Examples:

| Subdomain | Typical business question | Prominent rules |
| --- | --- | --- |
| Catalog | How are products presented and described? | Category structure, display attributes, publishing |
| Pricing | Which selling price applies in this case? | Price lists, price validity, customer segments |
| Promotions | Which offers can be applied and combined? | Promotion eligibility, validity windows, budget caps |
| Ordering | How are orders created and transitioned? | Order lifecycle, confirmation/cancellation criteria |
| Inventory | Which quantities can be sold or reserved? | Stock on hand, available to promise, reservations |
| Payments | Which transactions are authorized, captured, or refunded? | Confirmation flows, reconciliation, double-charge prevention |
| Fulfillment | How are items picked, packed, and handed over? | Warehouse selection, picking, packing, handoff |
| Identity | Who is accessing the system and with what permissions? | Authentication, identity, authorization |

A business capability like "ordering" may require coordinating multiple subdomains. **A process traversing multiple domains does not mean all domains must share the same model or transaction.**

### 2.3. Core, Supporting, and Generic Subdomains

In strategic Domain-Driven Design (DDD), subdomains can be viewed by their contribution to the competitive advantage of **the specific enterprise**.

A **Core subdomain** is where differentiation is won, requiring deep understanding and high-quality modeling. For instance, a 15-minute grocery delivery company may treat order allocation, micro-fulfillment inventory, and routing algorithms as core. Another marketplace might treat matching buyers with sellers as core.

A **Supporting subdomain** is necessary and customized to the business, yet contributes less directly to competitive differentiation. For example, internal return-handling workflows or internal content management might be supporting, depending on strategy.

A **Generic subdomain** addresses common needs where solid reusable or off-the-shelf solutions exist: login authentication, email delivery, document storage, payment processing via providers, and so on. Evaluate each case specifically; payments may be generic for an online store but core for a fintech company.

| Category | Evaluation question | Investment guidance |
| --- | --- | --- |
| Core | If we excel at this, will customers choose us because of it? | Invest domain experts, deep modeling, fast feedback loops |
| Supporting | Does it need customization for how our business operates? | Build sufficiently well, maintain clean boundaries |
| Generic | Is there a standard/commodity solution at a reasonable cost? | Prefer reuse or integration where appropriate |

**Classification is strategic and shifts over time.** It does not dictate that core must become a microservice, generic must be bought externally, or each category maps to a single service. The purpose is to focus design energy on the highest-value problems.

## 3. What Is a Bounded Context?

A **bounded context** is an explicit boundary within which a **domain model** and its language are understood consistently. Inside that scope, concepts like "order", "customer", "price", "product", and "completed status" have concrete definitions, attributes, and rules.

Outside the boundary, the same word may carry a different meaning. Do not force the entire organization to share one entity or one status set when business groups genuinely view concepts differently.

**Example of the word "order":**

- In the **Ordering Context**, an order is a purchase commitment comprising line items, locked-in checkout amounts, and confirmation/cancellation states.
- In the **Fulfillment Context**, an order may be viewed as a pick-and-deliver request needing packages, bin locations, and delivery attempts.
- In the **Billing Context**, needed details are receivables, invoices, taxes, and reconciliation.
- In the **Customer Support Context**, agents care about complaint history, refunds, and resolution reasons.

These four models can reference the same order ID without **sharing the same `Order` class**, sharing all fields, or directly mutating each other's state.

### 3.1. Ubiquitous Language: Shared Language Within a Context

**Ubiquitous language** is the language spoken jointly by domain experts and developers inside a bounded context. Class names, APIs, rules, events, and documentation should reflect vocabulary meaningful to domain users within that boundary.

Example in Inventory:

- "On hand": physical quantity inside the warehouse.
- "Reserved": quantity held for specific orders.
- "Available to promise": quantity that can be committed for sale under policy.
- "Release reservation": freeing part or all of held stock.

In Catalog, the word "available" might simply mean "product is listed for sale". Combining both concepts into a single boolean `isAvailable` easily mixes listing visibility with stock sufficiency. Separating contexts lets Catalog answer "is it published for sale?" while Inventory answers "how many units can be committed?".

### 3.2. Boundaries Apply to Models, Not Just Code

A bounded context defines:

- Which rules, terms, and invariants belong within the model's scope.
- Who has authority to decide business states and evolve their meaning.
- Which data is the source of truth for those rules.
- Which contracts external callers use to interact.
- Which changes can happen independently and which require coordination.

A boundary can be realized as a module inside a modular monolith, a set of packages with clear ports, or one or more independently deployed services. **Bounded context is not synonymous with process, API endpoint, repository, team, or database.**

## 4. Distinguishing Subdomain and Bounded Context

This distinction is frequently overlooked when decomposing microservices:

| Perspective | Subdomain | Bounded context |
| --- | --- | --- |
| Nature | A **problem area** of the business | A **scope within which a model and language apply** |
| Question | What problem does the business need to solve? | Inside this scope, what meanings and rules do concepts carry? |
| Source of discovery | Operations, capabilities, goals, business policies | Rules, terminology, models, responsibilities, and communication boundaries |
| Strategy | Core, supporting, generic | Model ownership, relationships with other contexts |
| When it changes | Business strategy or capabilities change | Model, rules, responsibilities, or coordination change |
| Design artifact | Subdomain map | Context map and model boundary architecture |

One subdomain may be served by **multiple bounded contexts** when several valid yet distinct models exist. For example, "Logistics" may have an internal warehouse operations model and an external carrier tracking model. Conversely, early on, a small bounded context may handle related parts of multiple subdomains when splitting yet offers no clear benefit.

**Do not force a one-to-one mapping** merely to make diagrams look neat. What matters is keeping business rules consistent inside each context while declaring and managing cross-boundary integration.

### 4.1. An Aggregate Is Not a Bounded Context

In tactical DDD, an **aggregate** is a cluster of objects with an aggregate root that enforces invariants needing consistency during state changes. A bounded context can contain multiple aggregates such as `Order`, `ReturnRequest`, and `CancellationPolicy`. An aggregate normally has a smaller scope than a context and helps define local transactions. One service can own multiple aggregates, whereas multiple services should not directly mutate the same aggregate.

Do not adopt "one aggregate per microservice" as a rigid rule; likewise, do not derive context counts from table or entity counts.

## 5. End-to-End Example: Omnichannel Commerce

Suppose a commerce platform lets customers browse products, apply promotions, place orders, reserve inventory, pay, and receive deliveries.

### 5.1. Decomposition at the Business Level

~~~text
Commerce Domain
|
+-- Product discovery / Catalog
+-- Pricing
+-- Promotions
+-- Ordering
+-- Inventory
+-- Payments
+-- Fulfillment
+-- Identity / Customer accounts
~~~

This is a **preliminary subdomain map**, not yet a microservices architecture. To identify bounded contexts, analyze how teams use terms and data.

### 5.2. Valid Models of the Same "Product"

| Context | "Product" or equivalent concept | What the context owns |
| --- | --- | --- |
| Catalog | Information for finding, comparing, and viewing | Display name, descriptions, images, taxonomy, publication status |
| Pricing | Subject of pricing policies | Regional prices, segment pricing, validity windows, currency |
| Inventory | SKU and stock quantity at warehouse locations | Reservations, stock movements, available quantity |
| Ordering | Line item the customer agreed to buy | Snapshot of name, SKU, unit price/discount at order time |
| Fulfillment | Unit to pick and pack | Dimensions, weight, picking bin, package item |

Catalog might rename a product tomorrow. **The item name and unit price on an already-confirmed order must not silently change with today's Catalog.** Ordering stores the snapshot required for the sales contract. Inventory does not need new marketing copy to determine reservation eligibility.

The same `productId`/SKU can appear across multiple contexts for cross-referencing. **Using the same identifier does not imply sharing the same model or data ownership.**

### 5.3. Each Context Decides Its Own Invariants

- Ordering decides when an `Order` can transition from `PENDING` to `CONFIRMED` or `CANCELLED`.
- Inventory decides whether a reservation is valid or exceeds sellable stock.
- Pricing decides pricing policies at quote time.
- Payments decides whether a payment attempt is authorized, captured, failed, or refunded.
- Fulfillment decides whether a package is picked, packed, dispatched, or delivered.

When Ordering needs to know "did stock reservation succeed?", it **sends a request through the Inventory contract**. It does not directly update Inventory's `inventory_reservation` table. When Billing needs to know an order is confirmed, it consumes data published under contract rather than JOINing Ordering tables directly.

### 5.4. Preliminary Context Map

~~~text
[Catalog Context] ----- ProductPublished ------> [Search Context]
       |
       +------ ProductSummary ------------------> [Ordering Context]
                                                 |       |
[Pricing Context] ---- PriceQuote ---------------+       |
                                                         |
[Inventory Context] <--- Reserve/Release ---------------+
       |                                                 |
       +------ ReservationResult ------------------------>+
                                                         |
[Payments Context] <--- ChargeRequest -------------------+
       |                                                 |
       +------ PaymentStatus ---------------------------->+
                                                         |
[Fulfillment Context] <--- OrderReadyForFulfillment -----+
       |
       +------ ShipmentStatus --------------------------> [Customer Support]
~~~

Arrows indicate **relationships and direction of information exchange**, without forcing HTTP, gRPC, or a message broker yet. A complete diagram also specifies **who owns the contract, who depends on whom, communication mechanisms, consistency guarantees, and error handling**.

## 6. Context Map: How Do Boundaries Collaborate?

A **context map** documents the bounded contexts present in a system and how their models connect. It captures both organizational and technical relationships: which system is upstream producing data, which is downstream consuming it, who holds authority to change contracts, and who bears the cost of adaptation.

Common patterns in strategic DDD:

### 6.1. Partnership

Two teams/contexts need tight coordination, jointly plan changes, and share responsibility for interactions. For example, Ordering and Fulfillment jointly design a new multi-leg delivery capability. Partnership carries coordination overhead, so it cannot be applied to every integration.

### 6.2. Customer–Supplier

An **upstream (supplier)** context provides data/services; a **downstream (customer)** context has its needs considered when the supplier designs and evolves APIs. For example, Inventory provides a reservation contract to Ordering, and Ordering helps define functional requirements for that contract. This pattern works well when both teams actively coordinate changes.

### 6.3. Conformist

Downstream adopts the model/contract dictated by upstream because it lacks significant leverage to negotiate changes. For example, a small app integrating an external SaaS provider's API cannot negotiate schema changes. This is pragmatic when model differences are minor; if differences are large, using the external model directly pollutes the codebase.

### 6.4. Anti-Corruption Layer (ACL)

A translation layer that **protects the internal model from the vocabulary and rules of another model**, especially when integrating legacy systems or external vendors.

For example, an external shipping system returns `orderStatus = "COMPLETED"` to mean "handed over successfully to the carrier", whereas in Ordering `"COMPLETED"` means "customer received the order". The ACL does not mechanically map both values to the same enum; it translates status by business meaning:

~~~text
Partner status: COMPLETED
      |
      v
[Shipping Partner ACL]
      |
      v
Fulfillment status: HANDED_OVER_TO_CARRIER

Not equivalent to:
Ordering status: DELIVERED_TO_CUSTOMER
~~~

An ACL can include adapters, translators, facades, validators, state-transition policies, and handling for missing fields. It is more than a field-renaming wrapper.

### 6.5. Shared Kernel

Two contexts share **a very small subset of the model** under joint maintenance—for example, a jointly governed value object. It reduces duplication but increases change coupling. Avoid turning a shared kernel into a dumping ground for every entity, DTO, enum, and database model across the enterprise.

### 6.6. Open Host Service and Published Language

A context can expose a stable public contract for multiple consumers (**Open Host Service**) using a well-documented, versioned exchange language with clear evolution rules (**Published Language**), such as an API contract or event schema. Consumers do not need to know the provider's internal database or domain entities.

For instance, rather than exposing raw JPA `OrderEntity` objects, Ordering publishes an `OrderConfirmed` contract containing `orderId`, `confirmedAt`, necessary line items, and a schema version. Fulfillment and Support consume it according to their own needs.

**Choose relationships based on actual leverage and collaboration realities.** On a single context map, different pairs of contexts can use different patterns. An enterprise does not have to use only one pattern.

## 7. Discovering Real Boundaries from Processes and Language

Good boundaries typically appear where **meaning, decision authority, business rules, data sources, or consistency requirements** change.

### Step 1 — Pick a Valuable Business Flow

For example: "Customer orders 2 items, pays successfully, and receives same-day delivery." Invite domain experts from sales, warehouse, finance, support, and operations to describe what actually happens, including exceptions.

### Step 2 — Sketch Domain Events Along a Timeline

Events can be described in the past tense:

~~~text
CartCheckedOut
  -> OrderPlaced
  -> StockReserved
  -> PaymentAuthorized
  -> OrderConfirmed
  -> PackagePacked
  -> PackageDispatched
  -> PackageDelivered
~~~

Event names here are **discovery prompts**, not a mandate to publish every event over a message broker. Actual operations might charge payment before reserving stock, or capture funds only upon delivery. Uncover actual ordering, exceptions, and invariants before locking down architecture.

### Step 3 — Ask "Who Decides?" at Each Step

- Who decides the final price? Pricing or Ordering?
- Who has authority to confirm sufficient stock? Inventory.
- Who is responsible for preventing double charges? Payments.
- Who holds authority to cancel an already-packed order? How does Ordering coordinate with Fulfillment by policy?
- Who emits an event meaning "order completed"? Ordering, Fulfillment, or both with distinct semantics?

Wherever the answer is "both update the same status", analyze further to separate **decision authority** from **tracking visibility**.

### Step 4 — Spot Homonyms with Different Meanings

Note when experts use the same word with different definitions:

- "Completed" in Payments means funds are captured; in Fulfillment it means the parcel is delivered.
- "Customer" in Identity is a login account; in Billing it is a legal entity or invoicing contact.
- "Price" in Catalog may be list display price; in Ordering it is the amount agreed at purchase time.
- "In stock" in Catalog may mean listing status; in Inventory it means available-to-promise.

These signal language boundaries. **Not every semantic difference requires creating a new microservice.**

### Step 5 — Find Invariants Needing Atomic Enforcement

For example: "No two reservations may jointly consume more than the available quantity of the same SKU at the same warehouse." This rule should be enforced by Inventory. A local Inventory transaction can protect it. The invariant "a CONFIRMED order must have a valid stock reservation" belongs to coordination with Ordering; it may require intermediate states, idempotency, and compensation rather than forcing a SQL transaction across multiple contexts.

Invariants belonging to the same model that frequently change together belong close together. However, do not lump an entire business chain into one context just because steps are related.

### Step 6 — Check Change Cadence and Ownership

Does the Pricing team frequently alter pricing rules without wanting to edit Ordering code? Do warehouse operators need to tune reservation policies independently? Would scaling Inventory separately deliver operational value? These practical differences inform service boundaries once the model is understood.

### Step 7 — Draw the Context Map and Validate with Experts

Document contexts, accountable owners, source data, inbound/outbound events/APIs, upstream/downstream directions, versioning policies, and failure cases. Walk through the diagram with business practitioners to avoid boundaries that only make sense in engineers' heads.

## 8. From Bounded Context to Microservice: Not Just Renaming

A common useful heuristic is **one microservice owns one cohesive bounded context**. Yet this is a design heuristic, not a law.

### 8.1. Three Possible Deployment Topologies

~~~text
A. Modular monolith
   [Commerce Application]
       |- Catalog Context (module)
       |- Ordering Context (module)
       |- Inventory Context (module)
   -> One runtime/deployment, explicit internal boundaries

B. Multiple microservices
   [Catalog Service]   [Ordering Service]   [Inventory Service]
     own model/data      own model/data       own model/data
   -> Separate deployable units, explicit API/event contracts

C. Hybrid
   [Commerce Core]
      |- Ordering Context
      |- Promotions Context
   [Inventory Service]  [Payments Service]
   -> Extract only boundaries with clear independent benefits
~~~

In A, contexts still maintain separate interfaces and models, simply without distributed overhead yet. In B, independent deployment brings benefits while requiring network, contract, and data consistency handling. In C, the business can evolve incrementally without splitting the entire system at once.

### 8.2. Criteria for Deciding to Extract a Service

- **Cohesion:** are the context's functions focused on a clear business responsibility?
- **Coupling:** do changes in the context frequently force other contexts to change as well?
- **Autonomous change:** can it be built, tested, and released independently while keeping contracts compatible?
- **Data ownership:** can the authoritative data owner be established and cross-boundary writes eliminated?
- **Consistency:** can the business tolerate latency and intermediate states?
- **Operational fit:** does the team have sufficient CI/CD, tracing, alerting, security, and network incident handling?
- **Business value:** does extraction resolve real release, scaling, or organizational bottlenecks?

When there is no clear benefit, a well-implemented bounded context inside a modular monolith is the right outcome. Conversely, splitting into 20 containers where every change requires simultaneous release signals a **distributed monolith**, regardless of how domain-oriented the service names sound.

## 9. Data Ownership and Cross-Context Integration

### 9.1. Model Ownership Matters More Than Database Server Ownership

Ordering can own Order data; Inventory owns Stock and Reservation; Payments owns PaymentAttempt and Refund. Each context must control its invariants and schema evolution.

In microservices, a common practice is **database-per-service by ownership**. Not every service requires a separate physical server immediately, but strictly restrict cross-schema read/write privileges and avoid SQL JOINs or transactions depending on another service's internals.

What not to do:

~~~sql
-- Inside Ordering Service: directly updating a table owned by Inventory
UPDATE inventory.stock
SET reserved_quantity = reserved_quantity + 2
WHERE sku = 'SKU-123';
~~~

Ordering should call a contract like `ReserveStock(commandId, orderId, sku, quantity)` and let Inventory decide acceptance or rejection.

### 9.2. Data Exchange: Request/Response and Events

**Request/response** (REST, gRPC) fits when querying or requesting an action requiring an immediate answer, such as quoting a price or reserving stock. It requires deadlines, timeouts, and safe retry policies.

**Domain events** describe an event that occurred inside a context using that context's language, such as `StockReserved`, `OrderConfirmed`, or `PaymentCaptured`. Downstream contexts can update their own read models without touching the source database. Events must have explicit contracts and version evolution support.

Not every field change warrants publishing an event. Business events should reflect facts that happened and carry meaning for consumers. When a read snapshot is needed, consumers can maintain their own projection, documenting acceptable staleness and resynchronization procedures.

### 9.3. Never Assume One Transaction Spans Multiple Contexts

If Order needs to reserve stock and collect payment, failures can occur between steps. Do not treat consecutive HTTP calls as an atomic transaction. You may need:

- Business states such as `PENDING`, `AWAITING_PAYMENT`, and `CONFIRMED`.
- Appropriate saga/orchestration or choreography to manage long-running workflows.
- Compensating actions such as releasing a reservation or issuing a refund under policy.
- Transactional outbox to couple local data writes with message publication.
- Idempotency keys to handle duplicate commands and messages upon retry.
- Reconciliation to detect and resolve lingering state discrepancies.

Example: Payment was captured, but the response timed out. Ordering **must not assume payment failed and retry with a new `paymentId`**. It must query status via the idempotency key or wait for a durable outcome per contract.

### 9.4. Contracts Should Not Leak Internal Entities

If Payment exposes its raw JPA `PaymentEntity` including table names, enum storage, and ORM relationships, consumers become tightly coupled to implementation details. Instead, publish a DTO or event designed for integration needs, with documented semantics, versioning, and compatibility policy.

Contracts can stay stable even when internal entities, storage engines, or algorithms change.

## 10. Java/Spring Boot Example: Preventing Model Leakage with an Anti-Corruption Layer

Suppose Ordering calls a legacy warehouse system. The warehouse uses the concept "allocation", whereas Ordering only needs the answer "was stock reserved for the order?". Ordering should not leak the warehouse's status enums throughout its domain model.

### 10.1. Business Port on the Ordering Side

~~~java
package com.example.ordering.domain;

import java.util.UUID;

// Language of the Ordering Context
public interface StockReservationPort {
    ReservationDecision reserve(
            UUID orderId,
            String sku,
            int quantity,
            String requestId
    );
}

public record ReservationDecision(boolean accepted, String reservationId) {
    public static ReservationDecision rejected() {
        return new ReservationDecision(false, null);
    }

    public static ReservationDecision accepted(String id) {
        return new ReservationDecision(true, id);
    }
}
~~~

The port uses vocabulary matching Ordering, hiding the warehouse system's field names and statuses. For brevity, the sample code omits full validation, exception hierarchies, transactions, and telemetry.

### 10.2. Adapter Translating External Model to Internal Model

~~~java
package com.example.ordering.infrastructure.inventory;

import com.example.ordering.domain.ReservationDecision;
import com.example.ordering.domain.StockReservationPort;
import org.springframework.stereotype.Component;
import java.util.UUID;

@Component
final class LegacyInventoryAdapter implements StockReservationPort {
    private final LegacyInventoryClient client;

    LegacyInventoryAdapter(LegacyInventoryClient client) {
        this.client = client;
    }

    @Override
    public ReservationDecision reserve(
            UUID orderId, String sku, int quantity, String requestId) {
        var response = client.allocate(new AllocationRequest(
                orderId.toString(), sku, quantity, requestId));

        return switch (response.status()) {
            case "ALLOCATED" ->
                    ReservationDecision.accepted(response.allocationId());
            case "OUT_OF_STOCK" ->
                    ReservationDecision.rejected();
            default ->
                    throw new IllegalStateException(
                            "Unknown allocation status: " + response.status());
        };
    }
}

// Exists only inside Ordering's adapter/infrastructure.
// Real client may use RestClient, WebClient, gRPC, or a vendor SDK.
interface LegacyInventoryClient {
    AllocationResponse allocate(AllocationRequest request);
}

record AllocationRequest(
        String externalOrderRef, String itemCode, int units, String key) {}

record AllocationResponse(String status, String allocationId) {}
~~~

In this example, `reserve` is an interface owned by Ordering; the infrastructure layer understands `"ALLOCATED"` and `"OUT_OF_STOCK"`. If the warehouse renames statuses or changes its API, adaptation stays primarily inside the adapter. Ordering's domain still speaks in terms of "reservation accepted/rejected".

Note: timeouts and **indeterminate** outcomes should not be mapped to "rejected". In production, you need an `UNKNOWN`/`PENDING` state, status lookup by `requestId`, or reconciliation; otherwise retries could create duplicate allocations. This snippet primarily illustrates **language and boundary**.

### 10.3. Why Package Names and Controllers Are Not Enough

A structure like:

~~~text
com.example.commerce
  |- catalog/
  |- ordering/
  |- inventory/
  |- payment/
~~~

is only a starting point. If package `ordering` directly imports `InventoryJpaEntity` or updates an inventory repository, the boundary is still breached. If you keep contexts inside a monolith, organize them as modules, define explicit public module APIs, keep implementations package-private where appropriate, and use dependency checks to catch unauthorized imports.

When a context is extracted into a separate service, business-meaningful interfaces and integration contracts remain intact; the adapter simply switches from an in-process call to network communication, reinforced with distributed fault resilience.

## 11. Signs of Misaligned Boundaries

**Slicing by technical layer:** `UserControllerService`, `UserBusinessService`, and `UserRepositoryService` running as three processes. One CRUD operation crosses multiple network hops with no autonomous business capability. These are "distributed layers", not good bounded contexts.

**Slicing by table:** each table `orders`, `order_items`, `addresses`, `order_statuses` gets its own service simply because table names differ. Order invariants end up scattered across complex calls and transactions. Analyze aggregates and contexts before deciding.

**Sharing all domain entities:** services import the same `common-domain.jar` containing Entities, JPA mappings, and all enums, forcing lockstep version bumps for minor edits. A Shared Kernel should include only elements with genuine shared governance and clear change procedures.

**Forcing homonyms into one meaning:** Payment's and Fulfillment's "Completed" share `OrderStatus.COMPLETED`, destroying semantics. Keep language context-specific and translate at integration boundaries.

**Multiple services writing the same table:** ownership is blurred; one team's schema change breaks another team. Establish a single owner enforcing rules and expose contracts for others to request changes.

**Every change forces lockstep releases:** despite having an API Gateway and Kubernetes, deployment coupling remains high. Inspect dependency directions, contract versioning, migrations, and compatibility.

**Vague event names:** events like `EntityUpdated` or `StatusChanged` force consumers to understand internal source structures. Describe specifically what happened, who emitted it, and what consumers may infer.

**Boundaries mirroring org charts:** Team A and Team B get two services, yet workflows and invariants constantly intertwine. Cross-check against actual business responsibilities and rates of change.

**Mandating one microservice per subdomain:** a subdomain is a problem space; splitting deployments is a deployment decision. Small or volatile contexts often belong together inside a modularized application.

## 12. A Boundary Design Workflow You Can Apply Right Away

### Phase 1 — Discover

1. Pick a high-value business area or customer journey undergoing frequent change.
2. Document subdomains, stakeholders, policies, and real terminology.
3. Run workshops/event storming to uncover normal and exception flows.
4. Spot ambiguous terms, contested write data, and invariants needing protection.
5. Propose bounded contexts named after **responsibilities**, not technologies.

### Phase 2 — Define Boundaries

1. Equip each context with a glossary and list of rules it decides.
2. Record key aggregates or entities and authoritative data sources.
3. Draw a context map: upstream, downstream, partnership, ACL, or shared kernel.
4. Define API/event contracts and the minimal data crossing boundaries.
5. List cross-context business journeys along with consistency/failure policies.

### Phase 3 — Make Deployment Decisions

1. Choose modular monolith, microservices, or a hybrid model based on current needs.
2. Weigh networking, migration, security, CI/CD, observability, and contract governance costs.
3. For services to extract, build public communication paths first and eliminate direct cross-writes.
4. Separate data by ownership, control migrations, enforce compatibility, and monitor errors.
5. Measure outcomes: independent release frequency, cross-cutting change count, cascading incidents, and recovery time.

A useful boundary design document can follow this template:

~~~text
Context: Inventory
Purpose: Manage stock quantities and committable reservations
Language: SKU, StockOnHand, Reservation, AvailableToPromise
Owns: stock ledger, reservation lifecycle, stock availability rules
Inputs: ReserveStock, ReleaseStock, ReceiveStock
Outputs: StockReserved, ReservationRejected, StockReleased
Invariants: Never commit beyond allowed stock thresholds
Upstream/Downstream: Interacts with Ordering and Fulfillment via contracts
Consistency: Local transaction for stock/reservation; eventual in external read models
Failure policy: timeout, idempotency key, retry, reconciliation
Deployment decision: extract when independent scaling/release delivers clear value
~~~

This template is illustrative. Real documentation must reflect industry specifics and approved business policies.

## 13. Analysis Exercises and Suggested Solutions

### Exercise 1 — Is "Customer" a Single Shared Model?

A company has a login system, a corporate billing system, and a customer support system. All three use the name `Customer`. Decide whether to create `common.CustomerEntity` for all apps to read and write.

**Suggested solution:** There is insufficient basis for a single shared entity. Identity cares about accounts, sessions, and access rights; Billing needs legal entities, billing addresses, and tax IDs; Support needs tickets, contacts, and interaction history. These are likely three distinct bounded contexts with identifier references and translation contracts. For any shared attributes, designate one owner and a synchronization strategy.

### Exercise 2 — Product in Catalog vs. Order

Catalog renames a product from "Basic Shirt" to "Basic Cotton Shirt". Should customer orders placed last week have their item name and unit price updated to match Catalog?

**Suggested solution:** Do not update unconditionally. Ordering generally needs to persist snapshots of terms agreed at order placement to reflect the sales commitment and support reconciliation. Catalog owns current descriptions; Ordering owns line items of historical transactions.

### Exercise 3 — Splitting Into Microservices by Subdomain

A 4-person team maintains a small ordering system with daily business changes, no distributed tracing yet, and 1–2 releases per week. They discover Ordering, Pricing, and Inventory are distinct business areas. Should they immediately split into three services?

**Suggested solution:** Not necessarily. They can start with a modular monolith featuring clear domain boundaries, internal APIs, and explicit ownership. Extract services when release, scaling, or organizational benefits outweigh distributed operational costs.

### Exercise 4 — The "COMPLETED" Status

A shipping partner sends status `"COMPLETED"`, meaning the parcel was picked up from the warehouse. Customer support interprets `"COMPLETED"` as the customer having received the parcel. How should this be handled?

**Suggested solution:** Recognize the semantic mismatch across contexts, name statuses explicitly, and apply an ACL at the integration boundary. Translate the partner's `"COMPLETED"` into `HandedOverToCarrier` (or an equivalent concept), never `DeliveredToCustomer` without valid delivery evidence.

### Exercise 5 — Cross-Boundary Order Flow

Ordering creates an Order, Inventory reserves stock, Payments collects payment. Payment succeeds, but the response times out. Can Ordering simply set `payment_status = FAILED` so the customer can re-order?

**Suggested solution:** Never infer an outcome from a timeout alone. Payment owns the transaction; use an idempotency key, query status, or wait for a durable event. The orchestration workflow should hold an indeterminate state and run reconciliation/compensation per policy.

### Exercise 6 — Spotting Bad Boundaries

A system has four apps: API App, Validation App, Business App, and Database App. Every request must traverse all four; every deployment updates all four to the same version. Does the system have four bounded contexts?

**Suggested solution:** There is no evidence of four independent business models. The current split follows technical layers and exhibits high deployment coupling. Decompose by business responsibility, language, and invariants before defining bounded contexts or microservices.

## 14. Questions to Ask in a Design Review

- Does the context name describe a **business capability** or merely a technical layer?
- Which terms mean different things in two contexts, and where are they translated?
- When a rule changes, which team has decision authority and where must edits happen?
- Who is the single owner of each business invariant and dataset?
- Does any other service write directly to the database or share internal entities?
- Do integration contracts specify semantics, versions, error behavior, and compatibility?
- What state will a timeout, duplicate event, or mid-flow failure produce?
- Can contexts release independently while keeping contracts compatible?
- Why is the current choice a microservice rather than a module in a monolith?
- Have domain experts validated the boundaries, and can they evolve as new insights emerge?

## 15. Key Takeaways

1. **A domain is the business area; a subdomain is a problem group; a bounded context is the boundary within which a domain model and language apply.**
2. **Core/supporting/generic** prioritizes modeling investment by competitive advantage; it does not directly dictate microservice count.
3. **One concept can have multiple valid models**: Catalog's `Product` differs from Inventory's `Product/SKU` and Ordering's `OrderLine`.
4. **A context map** clarifies collaboration, upstream/downstream directions, and model translation between contexts.
5. **Data ownership, invariants, contracts, and cross-context error handling** determine real autonomy; service names, endpoint counts, or container counts are insufficient.
6. **Bounded contexts can live inside a modular monolith.** Extract into microservices only when distributed overhead is outweighed by business and operational value.
7. **Boundaries are design hypotheses that can be refined**, validated through model consistency, cross-cutting change frequency, and safe evolution.
