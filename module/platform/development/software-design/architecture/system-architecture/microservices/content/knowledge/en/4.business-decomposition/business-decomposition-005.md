# Context Mapping and Relationships Between Owning Teams

## 1. Introduction: Why Drawing Microservices Boxes Is Not Enough

When decomposing a large system into Microservices, we often start with boxes like `Customer Service`, `Order Service`, `Payment Service`, and `Inventory Service`. Such a diagram shows anticipated components, yet fails to answer practical questions:

- **What does the word "customer" mean** in sales, payments, and customer support?
- Which service holds authority to decide whether an order is paid or inventory is reserved?
- Which team owns pricing calculation rules; which teams merely consume published quotes?
- When two teams need to change an API or an event definition, who must proactively coordinate?
- If a legacy system defines "order status" differently from the new system, who translates the interpretation?
- Which boundaries is a development team accountable for, and what must happen when those boundaries change?

These questions lie at the heart of **Context Mapping** in Domain-Driven Design (DDD): understanding **Bounded Contexts**, specifying the relationships between them, and clarifying collaboration among owning teams.

A Context Map is a map of **business meaning, ownership, and integration dependencies**. It complements container, network, and deployment diagrams. Infrastructure diagrams answer "where does software run and how do components call each other?"; a Context Map answers "which model holds within which scope, who decides that model, and how do two scopes interact?".

After this lesson, you will be able to:

1. Distinguish Domain, Subdomain, Bounded Context, Microservice, Team, and Context Map.
2. Draw a relationship map between contexts in an e-commerce problem.
3. Identify upstream/downstream roles and relationship patterns such as Customer–Supplier, Partnership, Conformist, Anti-Corruption Layer, Shared Kernel, Open Host Service, Published Language, and Separate Ways.
4. Document owning teams, authoritative data sources, integration contracts, and change-management practices.
5. Detect boundaries that cause tight coupling or contention over decision authority.
6. Use a Context Map to guide sound decomposition and development coordination decisions.

## 2. Foundational Concepts

### 2.1. Domain and Subdomain

A **Domain** is the problem space a business needs to solve, such as e-commerce. A **Subdomain** is a problem area with distinct business characteristics and capabilities, such as catalog management, pricing, ordering, payments, and shipping.

In DDD, subdomains can be categorized into:

- **Core:** capabilities delivering competitive differentiation that warrant careful modeling investment.
- **Supporting:** supports the core, typically not the primary source of differentiation.
- **Generic:** common capabilities that can be reused or bought off the shelf when appropriate.

Classification depends on **organizational strategy**. For an exchange platform, real-time pricing might be core; for a simple storefront, it might only be supporting. Never label something "core" solely because it is technically complex or critical to keep running.

### 2.2. Bounded Context

A **Bounded Context** is a boundary within which a domain model, business language, and consistency rules hold clear meaning. Each context uses terminology, invariants, processes, and data tailored to its mission.

Consider the same word **Order**:

- In **Ordering Context**, an Order is a purchase commitment comprising line items, locked prices, shipping address, acceptance, and cancellation states.
- In **Payment Context**, central concepts may be Payment Attempt, Charge, and Refund; Order ID is merely a reference to the payment request.
- In **Shipping Context**, an order may be viewed via Shipment, Package, Waybill, and Delivery Attempt. One Order may map to multiple parcels.

Models do not need to share one giant `Order` class. Bounded contexts let each team use precise concepts within the scope they own.

### 2.3. Ubiquitous Language

**Ubiquitous Language** is the shared language spoken by domain experts and engineering teams **within a single Bounded Context**. Vocabulary must be precise enough for discussions, APIs, events, source code, and tests.

For instance, inside Inventory, **AvailableStock**, **ReservedStock**, and **StockOnHand** must not be conflated. Inside Shipping, **ShipmentCreated** differs from **ShipmentDelivered**. Identical terms appearing in two contexts do not imply identical definitions.

### 2.4. Context Map

A **Context Map** depicts Bounded Contexts and **the types of relationships between them**. A map can be expressed as diagrams, tables, or written agreements. Each connecting edge should carry a business reason, dependency direction, and integration mechanism.

For example, an edge stating "Ordering uses payment results from Payments" is insufficient. You need to know which statuses Payments provides, what latency Ordering tolerates, who owns the contract, and what happens when a provider times out.

### 2.5. Owning Team

The **Owning Team** bears long-term responsibility for the model, contracts, operational quality, and evolution of an assigned context or capability. Ownership typically includes:

- Deciding term definitions and business invariants within agreed bounds.
- Developing, testing, deploying, operating, and resolving incidents for components the team manages.
- Maintaining API/event schemas, documentation, SLOs, and change procedures.
- Coordinating with dependent teams when contracts must expand or change.

One Bounded Context does **not** strictly correspond to one Microservice or one team. A context may temporarily reside inside a monolith module or split across multiple technical deployables. One team may manage several small contexts. What matters is having **clear conceptual boundaries and clear decision ownership**, avoiding multiple teams editing each other's data and rules without coordination.

## 3. Distinguishing Map Layers Within the Same System

| View layer | Primary question | Unit of observation | Example |
| --- | --- | --- | --- |
| Domain/Subdomain | Which capabilities does the business need? | Business problem area | Ordering, Payments, Shipping |
| Bounded Context | Which model and language hold in this scope? | Semantic boundary | Ordering, Payments, Fulfillment |
| Context Map | How do contexts relate and depend on one another? | Relationship edges, upstream/downstream, patterns | Ordering → Payments via payment contract |
| Team Ownership | Who decides, builds, and operates? | Accountable team | Team Commerce owns Ordering |
| Service Architecture | Which software components realize the capability? | APIs, apps, services, brokers | `order-service`, `payment-service` |
| Deployment | Where do components run, and in how many instances? | Pods, VMs, containers, processes | 3 replicas of `order-service` |

You cannot conclude two services should merge simply because they both query a legacy database; nor can you conclude two contexts are the same because both use the word "customer". Relationships across layers inform architectural judgment rather than imposing a one-to-one mapping rule.

During a migration, the **target Context Map** may differ from the **map of the currently running system**. Clearly distinguish current state from target state, noting what has migrated and what still depends on legacy.

## 4. End-to-End Example: An E-Commerce System

Suppose a business operates an online store. Customers browse products, check prices, place orders, reserve stock, pay, and receive deliveries. An initial business decomposition might include:

| Bounded Context | Primary model and invariants | Authoritative data source in scope | Example owning team |
| --- | --- | --- | --- |
| Identity & Customer Profile | Identity, profile, verified addresses | Customer identity/profile | Team Identity |
| Catalog | Products, SKUs, descriptions, merchandising attributes | Product catalog | Team Merchandising |
| Pricing | Pricing rules, promotions, applicability rules | Price rules, quotes | Team Pricing |
| Ordering | Cart converted to order, locked prices, order lifecycle | Order, order lines, order status | Team Commerce |
| Inventory | Available quantities, reservations, stock release | Stock balance, reservations | Team Inventory |
| Payments | Captures, gateway confirmations, refunds, reconciliation | Payment attempts, charges, refunds | Team Payments |
| Fulfillment & Shipping | Parcel preparation, waybills, delivery tracking | Shipments, tracking, delivery status | Team Logistics |
| Notifications | Notifications, templates, delivery outcomes | Notification jobs, delivery results | Team Engagement |

Team names and boundaries above are **design examples**, not a mandatory template for every organization. In smaller systems, Catalog and Pricing may live inside one context; at larger scale, Fulfillment and Carrier Integration may warrant separate boundaries.

Crucially, every box must carry **meaning and decision authority**. Naming something "Payment Service" does not clarify whether it manages settled money, acts as a gateway adapter, or merely exposes a UI API.

### An Illustrative Context Map

~~~mermaid
flowchart LR
    ID["Identity & Customer Profile\nTeam Identity"]
    CA["Catalog\nTeam Merchandising"]
    PR["Pricing\nTeam Pricing"]
    OR["Ordering\nTeam Commerce"]
    IN["Inventory\nTeam Inventory"]
    PA["Payments\nTeam Payments"]
    SH["Fulfillment & Shipping\nTeam Logistics"]
    NO["Notifications\nTeam Engagement"]

    OR -->|"reads verified identity/address"| ID
    OR -->|"fetches product details"| CA
    OR -->|"requests quote to lock price"| PR
    OR -->|"requests stock hold or release"| IN
    OR -->|"requests charge/refund"| PA
    OR -->|"requests shipment creation"| SH
    OR -->|"publishes OrderPlaced/OrderCancelled"| NO
    SH -->|"publishes ShipmentDelivered"| OR
    PA -->|"publishes PaymentSucceeded/RefundSucceeded"| OR
~~~

**Arrow convention for this diagram:** an arrow "A → B" means **A communicates with or invokes a capability of B**, except on edges explicitly labeled as events published by A. It **does not automatically define** DDD upstream/downstream roles. Upstream/downstream must be determined per relationship based on **model and contract influence**.

For instance, for profile lookups, Identity may be upstream supplying the contract while Ordering is downstream consuming it. For the `OrderPlaced` event published by Ordering, Ordering is upstream to Notifications in that event-consumption relationship. A pair of contexts can have **multiple interactions**, and upstream/downstream directions may differ across contracts; document each edge explicitly.

## 5. Defining Boundaries via Language and Business Invariants

To draw an accurate Context Map, first establish which questions each context owns the answers to.

### Example 1: "Product Price" Is Not a Single Value

Catalog speaks of **list price**, Pricing computes **post-promotion price** at a moment in time, and Ordering stores the **locked price at checkout**. If Pricing later updates price lists, already-confirmed orders normally do not retroactively change the amount owed.

One allocation of responsibility:

- Catalog owns SKU identity and product attributes.
- Pricing owns calculation algorithms, promotion eligibility, and time-bounded quote results.
- Ordering records line-item snapshots, prices, taxes/fees per the contract applied at checkout.
- Payments charges only the validated amount requested for the payment operation, without recalculating promotions.

If every team writes to one shared `price` table, no one bears final accountability for why an order received price X instead of Y.

### Example 2: "In Stock" Differs from "Reserved"

Inventory can publish sellable stock counts, yet a query asking whether stock exists does not mean a **reservation** succeeded. When multiple orders compete for the last units, Inventory must own the atomic reservation operation and return a `reservationId`/stock status to Ordering.

Ordering must not directly decrement balances in Inventory's database. Ordering receives `StockReserved` or `ReservationRejected` and updates its own order workflow accordingly.

### Example 3: "Paid" Is Not "Delivered"

Payments knows whether a transaction was confirmed by the gateway, is pending, or was refunded. Fulfillment knows whether a parcel was handed to the carrier or successfully delivered. Ordering aggregates those facts into the customer-facing order status.

Do not define one shared `status` enum and force every context to share the same interpretation. Use **status translation** at boundaries:

| Source context term/state | Receiving context | Receiver interpretation |
| --- | --- | --- |
| `PaymentSucceeded` | Ordering | Order has confirmed payment for the corresponding payment attempt |
| `RefundSucceeded` | Ordering | Corresponding refund obligation has been confirmed |
| `ShipmentCreated` | Ordering | Order has a waybill, not yet considered delivered |
| `ShipmentDelivered` | Ordering | Valid delivery proof exists to advance delivery state |
| `StockReserved` | Ordering | Valid reservation exists linked to the order and requested SKUs |

Separate models let each team evolve internal workflows without forcing every context to rewrite logic.

## 6. Upstream and Downstream: Whose Model Influences Whom?

Within a **specific integration relationship**, **upstream** is the side providing the model/contract/data that another side depends on; **downstream** is the side consuming it and having to react when that model/contract changes.

Example:

~~~text
[Payments: upstream providing PaymentSucceeded]
                    |
                    v
[Ordering: downstream interpreting event and updating order]
~~~

When Payments changes the meaning or schema of `PaymentSucceeded`, Ordering can be affected. Hence, the authority to publish a contract comes with responsibility for managing compatibility and announcing changes.

However, **upstream does not automatically mean the higher-priority team**; it describes the direction of model dependency. A major API consumer may request changes from upstream; upstream might also lack capacity to accommodate every consumer. Context Mapping records **social and technical dynamics** so both sides coordinate realistically.

### A Bidirectional Need with Distinct Contracts

Ordering calls Payments to collect funds:

~~~text
Ordering -- ChargePayment(command) --> Payments
Payments -- PaymentSucceeded(event) --> Ordering
~~~

On the `ChargePayment` contract, Payments owns payment execution capability and input validation rules. On `PaymentSucceeded`, Payments owns the confirmed monetary fact. Ordering owns the workflow decision "what should the order do next?". Both sides collaborate, without co-owning payment records.

### Minimum Questions per Edge

1. Who provides the contract, and who consumes it?
2. What is exchanged: commands, queries, events, files, or reference data?
3. Whose model defines terminology and validity constraints?
4. Are there semantic differences requiring translation?
5. Who approves compatible/breaking changes, publishes versions, and sets migration windows?
6. What assumptions apply regarding latency, availability, retries, idempotency, and security?
7. If upstream fails or changes its contract, how does downstream degrade gracefully?

An edge labeled only "REST" or "Kafka" merely describes transport, not the **Context Mapping relationship**.

## 7. Key Context Mapping Patterns

DDD offers several relationship patterns. They serve as **vocabulary to describe real dependencies and collaboration levels**, not checkboxes you must all use in every system.

### 7.1. Partnership — Tight Joint Coordination

Two teams have aligned goals and must proactively plan and synchronize changes at certain integration points. Neither team can simply publish a contract and leave the other on its own.

For example, Ordering and Fulfillment jointly build multi-leg split shipments per order. Ordering must revise its order model for split shipments while Fulfillment supports multiple waybills and status reconciliation. Both teams plan jointly, schedule integration testing, and coordinate releases.

**Fits when:** business outcomes demand frequent coordinated changes, both sides can commit, and mutual impact is high.

**Risk:** requiring joint meetings for too many decisions slows independent delivery. Limit Partnership to shared initiatives rather than blurring ownership everywhere.

### 7.2. Customer–Supplier — Downstream Has a Voice in the Contract

The **Supplier (upstream)** provides capabilities/contracts; the **Customer (downstream)** articulates needs and collaborates on tests so upstream serves real use cases effectively.

For example, Pricing serves Ordering. Ordering needs quotes with reference IDs, expiration windows, and price breakdowns; Pricing aligns its contract to support checkout locking. Ordering writes consumer-driven contract tests or sample payloads; Pricing verifies them prior to deploying changes.

**Fits when:** there is a clear internal provider–consumer relationship and both teams can negotiate.

**Risk:** Suppliers serving multiple consumers cannot prioritize every custom request if it distorts boundaries or bloats APIs.

### 7.3. Conformist — Downstream Follows Upstream's Model

Downstream adopts upstream's model because it lacks leverage to request upstream changes, and building a separate defensive model yields insufficient benefit.

For example, a reporting service consumes an external SaaS platform's API with fixed schemas and definitions. The reporting team writes necessary adapters while largely conforming to the available contract.

**Fits when:** upstream's model is acceptable, dependency scope is narrow, and building an isolated model isn't justified.

**Risk:** vendor terminology and assumptions seep deep into your domain if used directly across modules.

### 7.4. Anti-Corruption Layer (ACL) — Protecting Downstream's Model

An **ACL** is a translation layer between two contexts with divergent models, preventing downstream from adopting upstream's vocabulary or data structures.

For example, a legacy ERP uses `OrderStatus=90` to mean "reconciliation workflow closed", whereas the new Ordering context needs explicit statuses `ACCEPTED`, `PAID`, `FULFILLING`, `DELIVERED`. The adapter layer interprets code 90 according to source semantics and translates it into **an accurate concept**, instead of blindly equating `90 = DELIVERED`.

~~~mermaid
flowchart LR
    LEG["Legacy ERP\nlegacy status codes and rules"] --> ACL["Anti-Corruption Layer\nadapter + translator"]
    ACL --> NEW["Ordering Context\nnew order model"]
~~~

Conceptual translation example:

~~~java
public interface LegacyOrderGateway {
    LegacyOrderDto findByLegacyId(String legacyId);
}

// Illustrative structure; types are defined by the application.
public final class LegacyOrderTranslator {
    public ExternalOrderSnapshot translate(LegacyOrderDto legacy) {
        // Business mapping must be verified with the ERP owner.
        // Never map an ambiguous status code directly to DELIVERED.
        return new ExternalOrderSnapshot(
            legacy.externalId(),
            legacy.totalAmount(),
            translateLegacyStatus(legacy.statusCode())
        );
    }

    private ExternalOrderState translateLegacyStatus(String code) {
        return switch (code) {
            case "10" -> ExternalOrderState.RECEIVED;
            case "20" -> ExternalOrderState.PROCESSING;
            case "90" -> ExternalOrderState.CLOSED_IN_ERP;
            default -> ExternalOrderState.UNKNOWN;
        };
    }
}
~~~

This illustrates the translator structure; it does not claim real ERPs use codes `10/20/90`. An ACL requires tests backed by realistic fixtures confirmed by the upstream owner.

**Fits when:** integrating legacy systems, external vendors, other organizations' contexts, or models with incompatible semantics.

**Risk:** an unowned ACL can grow into a "pass-everything-through" service mixing business rules. Place translation strictly at boundaries where needed.

### 7.5. Open Host Service (OHS) — Stable Public Integration Surface

Upstream intentionally exposes a standardized integration surface for multiple downstream consumers instead of crafting bespoke APIs for each one.

For example, Payments exposes well-defined APIs for querying transaction status, initiating refunds, and subscribing to payment events for Ordering, Customer Support, and Reconciliation.

**Fits when:** multiple consumers need similar core capabilities and the upstream team can maintain a shared contract.

**Risk:** an overly broad API or one leaking internal database structures locks down domain evolution.

### 7.6. Published Language (PL) — Published Exchange Language

A Published Language is an agreed, published exchange schema/data definition—typically an API schema, event schema, or standard specification. This language **does not have to mirror any context's internal domain model**.

For example, Payments publishes an event:

~~~json
{
  "eventId": "evt-pmt-100",
  "eventType": "PaymentSucceeded",
  "eventVersion": 1,
  "orderId": "ORD-1001",
  "paymentId": "PAY-101",
  "capturedAmount": 500000,
  "currency": "VND",
  "occurredAt": "2026-11-11T10:00:00Z"
}
~~~

Ordering uses this published contract to advance its workflow without depending on Payments' internal `provider_attempt` table. OHS frequently pairs with PL: **OHS** refers to the integration surface upstream opens; **PL** refers to the vocabulary and data schema used across that exchange.

**Risk:** publishing a schema without clear field meanings, emission triggers, and versioning rules causes semantic integration bugs even when JSON parses cleanly.

### 7.7. Shared Kernel — Narrow Jointly Owned Model Subset

Two collaborating Bounded Contexts **co-own a narrow, critical subset of model or code**, and any change to the shared piece must be mutually agreed upon.

For instance, two internal finance contexts might share a tightly controlled `Money` model specifying amount, currency, and rounding rules. However, sharing entire `Order`, `Payment`, and `Shipment` entities plus all validations eliminates independent evolution.

**Fits when:** shared concepts are genuinely stable, scope is tiny, and both teams have explicit governance.

**Risk:** a Shared Kernel ballooning into a "shared domain library" holding all classes, forcing multiple teams into lockstep releases for small updates.

### 7.8. Separate Ways — Avoiding Integration When Unneeded

Two contexts solve similar problems with independent models and **no direct dependency**, when integration benefits are smaller than coordination costs.

For example, two internal analytics systems categorize customers for different goals; turning both taxonomies into one shared enum is unnecessary if there is no business need to exchange classifications.

**Fits when:** duplication is deliberate, synchronization cost is high, and semantic differences are justified.

**Risk:** can produce duplicate data, governance friction, or inconsistent customer experiences where a single source of truth actually mattered.

### Quick Pattern Comparison

| Pattern | How teams interact | Illustrative scenario | What to watch out for |
| --- | --- | --- | --- |
| Partnership | Tight coordination, shared change schedule | Ordering + Fulfillment launching split shipments | Clear decision rights and sync schedule |
| Customer–Supplier | Consumer negotiates needs with provider | Ordering needs quotes from Pricing | Contract tests and prioritization process |
| Conformist | Consumer accepts upstream's model | App consuming rigid SaaS API | Contain dependency spread |
| ACL | Consumer translates source model into its own | Legacy ERP → new Ordering | Semantic mapping, unknown code handling |
| OHS | Provider opens stable surface to many consumers | Payments exposing internal API | Avoid leaking implementation details |
| Published Language | Use published exchange schema and terms | `PaymentSucceeded` v1 | Versioning, semantics, consumer compatibility |
| Shared Kernel | Co-maintain a small shared model | Shared `Money` value object | Keep scope tiny, transparent shared ownership |
| Separate Ways | No direct integration | Two separate classifications for different goals | Avoid divergence where single truth is needed |

**Note:** One relationship can combine multiple patterns, e.g., **Customer–Supplier + OHS + Published Language**. A downstream context can place an ACL even in front of an official upstream API. Patterns describe architectural choices and team dynamics, not "maturity scores".

## 8. Tying the Context Map to Owning Teams

A context map becomes operationally useful only when participants know **who answers business questions, who updates contracts, who receives pages, and who owns broken integrations**.

A practical ownership table should include:

| Context | Accountable owner (example) | Decision authority | Provided contracts | Key dependencies |
| --- | --- | --- | --- | --- |
| Ordering | Team Commerce | Order lifecycle, cancellation rules, aggregate status | Order API; `OrderPlaced`, `OrderCancelled` | Pricing, Inventory, Payments, Fulfillment |
| Pricing | Team Pricing | Quotes, pricing conditions, promotions | Pricing Quote API | Catalog, campaign data |
| Inventory | Team Inventory | Reservations, available stock, restocking rules | `ReserveStock`; `StockReserved/Rejected` | Warehouse/WMS |
| Payments | Team Payments | Captures/refunds, reconciliation, webhook handling | Payment API; `PaymentSucceeded/Failed` | PSP/bank |
| Fulfillment | Team Logistics | Parcels, waybills, delivery states | Shipping API; `ShipmentCreated/Delivered` | Carriers |

An **Accountable owner** is a single point of final accountability for changes and operations of a context. Other roles participate, while decision rights stay clear:

- **Business:** Product Owner/domain expert confirms meanings and rules.
- **Technical:** Owning team manages implementation, performance, security, and schemas.
- **Operational:** On-call/service owner receives alerts, resolves incidents, investigates root causes.
- **Consumer:** Downstream teams validate integration needs, compatibility, and data consumption constraints.

These do not have to be four separate people or groups. Many organizations assign one end-to-end team to cover most roles. What matters is **leaving no responsibility unowned**.

### Team ↔ Context Is Not Always 1:1

Reasonable configurations include:

- **One team, one context:** concentrates ownership; works well when workload fits.
- **One team, multiple small contexts:** suits smaller systems; still keep model boundaries and contracts crisp.
- **One context, multiple teams:** occurs at large scale; needs clear governance/decision authority so teams do not build conflicting interpretations.
- **Shared platform, multiple product teams:** platform team owns infrastructure/runtime; domain teams retain ownership of business semantics and rules.

Do not mechanically rename services after departments. Org structures change faster than domain models. Update the Context Map whenever real ownership changes.

## 9. Step-by-Step Workflow for Building a Context Map from Real Business Operations

### Step 1 — Define Scope and Objective

Select a clear end-to-end business flow, such as **customer places order through successful delivery**. State the current goal: finding boundaries to break up a monolith, clarifying ownership, reducing release coupling, or aligning contracts before scaling.

If studying only order placement, do not try to map the whole enterprise at once. A focused scope ensures accurate terminology verification.

### Step 2 — Invite the Right Business and Technical Representatives

Include people who understand ordering rules, warehouse operations, payments, shipping, and current systems. Each contributes terms, edge cases, and responsibilities. Avoid relying solely on database diagrams or slicing by table names.

An **Event Storming** session can start with business events:

~~~text
ProductSelected
    → PriceQuoted
    → OrderPlaced
    → StockReserved
    → PaymentSucceeded
    → ShipmentCreated
    → ShipmentDelivered
~~~

Then add error branches: `StockReservationRejected`, `PaymentFailed`, `RefundRequested`, `RefundSucceeded`, `ShipmentCreationFailed`. Event flows expose **who knows which facts** and **which business decisions must occur**.

### Step 3 — Group Events and Terms by Consistent Model

Question each term:

- Does "Order" mean the same thing to sales and shipping?
- Does "Paid" mean authorized, captured, or settled?
- Does "Available stock" already deduct expired reservations?
- Do "Cancel" before and after waybill creation follow the same process?

Wherever language, invariants, and lifecycles diverge are candidates for **context boundaries**. Never use table count or source-file count as the sole criterion.

### Step 4 — Identify Sources of Truth and Mutation Authority

For every key dataset, answer:

1. Which context **creates** the data?
2. Which context holds authority to **change its state**?
3. Do other contexts read via API, events, projections, or replicas?
4. If data diverges, **which source has authority to arbitrate**?
5. Which invariants require local transactions and strong consistency?

For example, Inventory is the source of truth for reservations; Ordering may store `reservationId` and received status, but does not independently decide actual reserved stock counts.

### Step 5 — Draw Relationship Edges with Dependency Directions

Do not merely connect boxes. Every edge must attach a **concrete contract** specifying:

- Consumer/downstream and provider/upstream for that contract.
- Source terms and target terms.
- Appropriate collaboration pattern.
- Transport: synchronous API, events, batch/file, adapter.
- Freshness needs, acceptable latency, retries, and error handling.
- Contract owner and downstream point of contact.

If two contexts exchange multiple types of information, draw separate meaningful edges instead of cramming them into one ambiguous line.

### Step 6 — Assign Accountable Teams and Change Processes

Record a primary owner for every context and published contract. List key consumers, design reviewers, and breaking-change notification procedures. An unowned API easily breaks or gets abandoned during rushed releases.

### Step 7 — Walk Through One Success Flow and One Failure Flow

Trace order `ORD-1001` step by step:

- Who locks the price? Who reserves stock? Who captures funds?
- If Payments times out while charging, who verifies the outcome?
- If Shipping cannot create a waybill, who decides whether to cancel or switch carriers?
- When `RefundSucceeded` arrives late, who updates Order and who notifies the customer?

If a decision requires two teams updating a shared database inside an implicit transaction, revisit the boundary.

### Step 8 — Annotate Confidence Levels and Keep Updating

Tag edges as:

- **As-is:** relationship exists in the live system.
- **To-be:** agreed target design relationship.
- **Under discussion:** data, owner, or contract terms not yet settled.
- **Legacy transition:** interaction partially migrating through an ACL or adapter.

A map is a living artifact that evolves with the system, not a one-off diagram filed away. Update it whenever business rules, ownership, or contracts shift materially.

## 10. Template for Recording a Context Map Relationship

Example contract between Ordering and Payments:

~~~yaml
relationship:
  name: Ordering uses Payments
  upstreamContext: Payments
  downstreamContext: Ordering
  businessCapability: charge-and-refund
  relationshipPatterns:
    - Customer-Supplier
    - Open-Host-Service
    - Published-Language
  owner:
    upstreamTeam: Team Payments
    downstreamTeam: Team Commerce
  integration:
    command: ChargePayment
    events:
      - PaymentSucceeded
      - PaymentFailed
      - RefundSucceeded
    transport: asynchronous-messaging
    contractVersion: "1"
    correlationKey: orderId
    idempotencyKey: paymentOperationId
  semantics:
    paymentSucceeded: "The corresponding payment capture has been confirmed."
    timeout: "Outcome unknown; must query or reconcile."
  failurePolicy:
    retry: bounded-with-backoff
    ambiguousResult: reconciliation-required
  changeManagement:
    ownerApproval: Team Payments
    consumerReview: Team Commerce
    compatibility: backward-compatible-first
~~~

This YAML template is an **illustrative design artifact**, not a standard schema or configuration file loaded by a framework. Substitute real contract details when applying it.

A well-documented relationship answers:

- Who publishes `PaymentSucceeded` and when is emission allowed?
- Is the event amount expected, authorized, captured, or settled?
- Can events arrive duplicated or late?
- If `ChargePayment` arrives twice with the same `paymentOperationId`, what must happen?
- Who gets paged if `PaymentSucceeded` occurred yet Order stays `PENDING` too long?
- What may change within version 1 without breaking consumers?

## 11. Data Contract Example: Same Meaning Without Sharing Internal Models

Suppose Payments processes a charge for `ORD-1001`.

**Inside Payments**, the domain model may include:

~~~text
PaymentAttempt
    attemptId
    provider
    providerTransactionId
    orderReference
    amount
    currency
    status
    failureReason
    settlementReference
~~~

**Inside Ordering**, the model needs details suited to the order lifecycle:

~~~text
OrderPaymentSummary
    orderId
    acceptedPaymentId
    confirmedAmount
    currency
    paymentState
    confirmedAt
~~~

Ordering does not need to copy every `PaymentAttempt` field from Payments. Both contexts only need to agree on a **Published Language** at the boundary, for instance:

~~~json
{
  "eventId": "evt-100",
  "eventType": "PaymentSucceeded",
  "eventVersion": 1,
  "occurredAt": "2026-11-11T10:00:00Z",
  "correlationId": "checkout-1001",
  "orderId": "ORD-1001",
  "paymentId": "PAY-101",
  "amount": 500000,
  "currency": "VND"
}
~~~

This sample event includes only fields needed by the use case. In production, define exact **currency units, partial payment behavior, refunds, event versioning, and sensitive-data protection rules**.

A consumer can maintain an adapter:

~~~java
public final class PaymentEventMapper {
    public OrderPaymentUpdate toOrderUpdate(PaymentSucceededEvent event) {
        return new OrderPaymentUpdate(
            event.orderId(),
            event.paymentId(),
            event.amount(),
            event.currency(),
            PaymentState.CONFIRMED
        );
    }
}
~~~

Records/interfaces/classes in the snippet are assumed defined in their respective modules. The key idea is **translating integration events into Ordering's concepts**, rather than depending on Payments' internal entities or database schema.

When payments evolve to support multiple captures, Ordering must deliberately update its consumption model. Never assume `PaymentSucceeded` means "order paid in full" without verifying definitions and emission rules.

## 12. How Does a Context Map Guide Integration Choices?

Different edges can lead to different technical choices.

### 12.1. Synchronous APIs When Immediate Answers Are Required

Ordering may call Pricing for a quote prior to locking an order. Results must be sufficiently fresh with explicit expiration windows. APIs need proper timeouts and retries, and clients should not hold database transactions open while waiting on slow external services.

If Pricing is unavailable, checkout may reject with a clear message or honor a still-valid quote under agreed policy. Never silently pull stale cached prices unless policy permits it.

### 12.2. Asynchronous Events to Publish Facts

Ordering can emit `OrderPlaced` after persisting the order; Notifications listens to send confirmations. Notifications needs no permission to mutate order states. Events reduce temporal coupling, while requiring duplicate handling, latency tolerance, and replay capability.

When updating a database and publishing events, **Transactional Outbox** helps prevent committing successfully while losing the event. Consumers must remain idempotent because messages can arrive multiple times.

### 12.3. Commands and Sagas for Multi-Context Workflows

An ordering flow involving `ReserveStock`, `ChargePayment`, and `CreateShipment` spans multiple data owners. There is no default ACID rollback across all contexts. A Saga or process manager can track progress and trigger compensations when needed, such as `ReleaseStock` or `RefundPayment`.

**A Saga coordinates the flow** without taking over local decision authority: Inventory decides whether stock can be held, Payments confirms monetary outcomes, Fulfillment confirms waybills. Ordering/Saga picks the next step under the agreed checkout policy.

### 12.4. Projections for Aggregated Reads

An "Order Details" screen needs product names, prices, payment status, and tracking. You do not have to grant direct SQL access to every context's tables. You can aggregate via APIs or maintain a dedicated read projection fed by events.

Projections may **lag behind the source**; UIs should communicate update freshness and effective timestamps. Arbitration authority still belongs to each fact's owning context.

## 13. Cross-Context Transactions and Fault Tolerance

Suppose Pricing provides quotes, Inventory reserves stock, Payments collects payment, and Fulfillment creates shipments. The Context Map defines the contracts:

~~~mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant O as Ordering
    participant P as Pricing
    participant I as Inventory
    participant M as Payments
    participant F as Fulfillment

    C->>O: Place order
    O->>P: GetPriceQuote
    P-->>O: Valid quote
    O->>O: Lock price and save Order
    O->>I: ReserveStock
    I-->>O: StockReserved
    O->>M: ChargePayment
    M-->>O: PaymentSucceeded
    O->>F: CreateShipment
    F-->>O: ShipmentCreated
    O-->>C: Order is being fulfilled
~~~

The diagram depicts business sequence; not every arrow has to be synchronous HTTP. Depending on architecture, commands and events may travel via a broker.

If **Inventory rejects**, Ordering stops before charging payment. If **Payments declines after stock hold**, Ordering/Saga instructs Inventory to release the reservation. If **Payments confirms capture yet Fulfillment cannot create a shipment**, business policy may retry another carrier or cancel the order and request a refund. Every compensation step needs tracked state and confirmation; never equate a timeout with "failed" when the downstream party may have succeeded.

The Context Map clarifies who answers each question:

| Incident | Owner of truth / action | Who must react |
| --- | --- | --- |
| Invalid price quote | Pricing verifies rules/quote | Ordering rejects or requests a fresh quote |
| Insufficient inventory | Inventory decides reservation | Ordering updates order |
| Ambiguous financial transaction | Payments reconciles with gateway | Ordering holds pending state |
| Overdue refund | Payments processes and confirms refund | Ordering/Saga keeps tracking compensation |
| Failed shipment creation | Fulfillment confirms reason | Ordering decides retry/cancel per policy |
| Customer missed notification | Notifications checks redelivery | Ordering does not undo core business state |

Having one team own each fact prevents multiple systems from reaching conflicting final conclusions.

## 14. Contracts, Versioning, and Cross-Team Change Management

A Bounded Context evolves independently **within the bounds of its committed contracts**. That does not mean changing schemas arbitrarily. When downstream relies on upstream, both teams need compatibility safeguards.

### 14.1. Contracts Must Describe Semantics, Not Just Structure

For `PaymentSucceeded`, documentation should clarify:

- What condition triggers Payments to emit the event?
- How many successful payments can a single order have?
- Currency units and rounding rules?
- Are partial payments, chargebacks, or refunds possible?
- Can events arrive duplicated, delayed, or out of order?
- Which fields are required versus nullable?
- If callbacks are lost, what query/reconciliation mechanism does the producer expose?
- What policy governs sensitive data in payloads and logs?

Two JSON payloads sharing identical field names yet carrying altered meanings still constitute a **breaking semantic change** for consumers.

### 14.2. Example of a Compatible Change

If Payments adds a new optional field, older consumers ignoring unknown fields keep working. Yet changing `capturedAmount` from VND to thousands of VND without changing field names, schemas, or versions can cause severe downstream miscalculations.

Common guidelines:

1. Prefer adding optional fields with clear defaults/semantics where appropriate.
2. Never remove or alter the meaning of fields actively used by consumers without a migration plan.
3. For breaking changes, publish a new version, provide a parallel run window, and set a deprecation cutoff.
4. Use schema validation and consumer-driven contract tests to catch risks early.
5. Monitor live consumer usage before retiring old contracts; documentation alone never proves zero remaining dependents.

### 14.3. Change Decision Rights

Upstream is responsible for the quality and consistency of published contracts. Downstream is responsible for validating its own assumptions. Under Customer–Supplier or Partnership, commit realistically to reviews and coordination.

A **Contract Ownership Record** may look like:

~~~text
Contract: PaymentSucceeded v1
Producer: Payments / Team Payments
Consumers: Ordering, Reconciliation
Semantics owner: Payments product/domain owner
Schema owner: Payments engineering
Compatibility rule: no breaking changes within v1
Change review: consumer teams notified before release
Support: on-call Team Payments
Deprecation: announce, measure use, migrate, remove by agreed policy
~~~

Do not use ownership to block all change; use it to reduce surprises for dependent teams and govern evolution cleanly.

## 15. When to Adjust Context Boundaries or Owning Teams

Context Maps often expose flawed decompositions.

### Scenario A — One Business Rule Split Unnaturally Across Two Places

Suppose post-discount pricing logic sits half in Ordering and half in Payments. Every promotion tweak requires editing two codebases and risks mismatched totals. Re-evaluate the pricing decision owner—perhaps consolidating logic in Pricing so Ordering locks a quote and Payments charges the confirmed amount.

### Scenario B — An Overly Broad Context

Suppose "Commerce Context" contains catalog, pricing, checkout, payments, and shipping, with clashing terminology and incompatible release cadences. You can split by invariants and value streams, provided new integration contracts are defined before separating runtimes.

### Scenario C — One Data Source with Two Writers

Both Ordering and Inventory directly update `quantity_available`. When concurrent updates collide, nobody knows which is right. Establish one authority for inventory decisions and move the other team onto an appropriate API/command/event.

### Scenario D — Good Boundaries, Overloaded Team

One team owns three separate contexts because the organization started small; as the system grows, the team misses SLOs and slows down. Reassign team ownership while keeping context boundaries intact, without rebuilding the domain model.

### Scenario E — Constantly Shifting Team Names

If a Context Map uses department names as domain names, every reorganization makes the map confusing. Keep **business capability names stable**, updating only owning-team and contact fields.

### Signals That Boundaries Need Re-Examination

- Two teams constantly need synchronized deployments for minor changes.
- One business operation requires a transaction updating private data across multiple contexts.
- Multiple owners hold write privileges to the same table.
- Events leak full internal entities and consumers rely on every field.
- The same term carries two meanings while code shares one class.
- A "shared" module bloats with domain logic from multiple teams.
- Upstream changes silently break downstream due to missing contract tests.
- Nobody knows which team owns a stuck event or data discrepancy.

These signals warrant **investigation**, not an automatic mandate to spin up another Microservice. Sometimes the right fix is a clean module, an ACL, a new contract, or reassigning ownership.

## 16. Capturing the Context Map as an Operational Table

A map should be easy to audit. Use a template like:

| Field | Question to answer |
| --- | --- |
| Context | Which model and business capability lie inside the boundary? |
| Owning team | Who owns development, contracts, and operations? |
| Upstream/downstream | For this contract, who publishes the model and who depends on it? |
| Relationship pattern | Partnership, Customer–Supplier, ACL, Conformist, etc.? |
| Contract | Which API/event/schema carries the information? |
| Ownership of facts | Which data or decision belongs to which source? |
| Translation | Are there terms with differing meanings requiring mapping? |
| Consistency | Is immediate sync needed or is eventual consistency acceptable? |
| Failure handling | Timeouts, retries, duplicates, compensation, manual review? |
| Change policy | Versioning, compatibility testing, notification, and deprecation rules? |

Condensed example:

| Downstream | Upstream | Relationship | Contract | Ownership/risks |
| --- | --- | --- | --- | --- |
| Ordering | Pricing | Customer–Supplier | `GetPriceQuote` | Pricing owns quotes; Ordering locks snapshot |
| Ordering | Inventory | Customer–Supplier | `ReserveStock`, `StockReserved` | Inventory owns reservations; idempotent retries |
| Ordering | Payments | Customer–Supplier + PL | `ChargePayment`, `PaymentSucceeded` | Payments owns capture; timeouts need reconciliation |
| Ordering | Legacy ERP | ACL + Conformist | Legacy Order API | Translate statuses, keep legacy codes out of domain |
| Notifications | Ordering | OHS/PL on Ordering side | `OrderPlaced` | Notifications consumes, never mutates orders |
| Support Read Model | Shipping | PL | `ShipmentDelivered` | Shipping is source of truth for delivery |

An edge does not need to pick only one pattern. Avoid naming a pattern without documenting its **technical consequences and collaboration rules**.

## 17. Practice Workshop: Building Your Own Context Map

Suppose a company wants to launch **multi-shipment split delivery per order** because items may sit across different warehouses. Follow these steps:

1. List terms needing clarification: Order, OrderLine, Reservation, Package, Shipment, DeliveryAttempt, PaidAmount, Refund.
2. Assign owning contexts per concept. `OrderLine` belongs to Ordering; `Reservation` belongs to Inventory; `Shipment` belongs to Fulfillment.
3. Sketch key events: `OrderPlaced`, `StockPartiallyReserved`, `ShipmentCreated`, `ShipmentDelivered`, `ShipmentFailed`.
4. Decide whether one Order can map to multiple Shipments, and define Ordering's aggregate status during partial delivery.
5. Identify the team holding authority to declare an order "fully delivered" by business rules, distinct from a single `ShipmentDelivered`.
6. Determine the Ordering–Fulfillment relationship: does the new feature require Partnership, or is Customer–Supplier enough?
7. Design line-item delivery quantity contracts; avoid copying internal `Shipment` entities directly.
8. Document failure cases: one shipment damaged, partial refunds, customer cancelling undelivered items.
9. Check backward compatibility with legacy clients expecting only a single `trackingCode`.
10. Produce both a current-state Context Map and a target Context Map, listing owners for each change.

### Self-Check Questions

**Question 1.** Does having one team manage two different Bounded Contexts violate DDD principles?

Not necessarily. What matters is preserving separate language, models, and ownership per context. Team count does not have to equal context count.

**Question 2.** Ordering calls Payments' API—who is upstream?

In the relationship where Ordering consumes payment capabilities exposed by Payments, Payments is upstream on that contract and Ordering is downstream. Identify the specific contract rather than guessing solely from network call direction.

**Question 3.** Both contexts have a `Customer` class—should they share a common domain library?

Not automatically. In Identity, `Customer` may represent credentials and permissions; in Billing, `Customer` may represent a legal payer and invoicing details. When meanings differ, two independent models with boundary mapping are usually cleaner than forcing one shared class.

**Question 4.** If we already have a Published Language, do we still need an ACL?

Possibly yes. Published Language standardizes exchange schemas; an ACL shields the consumer's model when source terminology differs. A clean event schema does not eliminate semantic translation needs.

**Question 5.** Does one context having multiple Microservices defeat the point of a Bounded Context?

Not automatically. A Bounded Context is a model/language boundary. Multiple deployables may serve one context, though you must be careful not to split databases and behavior in ways that fracture business invariants.

**Question 6.** If changing `PaymentSucceeded` causes no consumer JSON parse errors, is the change backward compatible?

No. Business meaning may have shifted while syntax remained valid. Contract tests and documentation must verify semantics as well.

**Question 7.** Why draw a Context Map before deciding how to split containers?

Because business boundaries, data ownership, and change relationships determine application and API structure. Splitting processes before understanding boundaries merely turns local calls into network calls while preserving tight coupling.

## 18. How to Read a Context Map in a Design Review

When reviewing a diagram, walk through in order:

1. **Meaning:** does each context have crisp language and invariants?
2. **Source of truth:** is every fact owned decisively by exactly one context?
3. **Relationships:** are upstream/downstream roles and collaboration patterns noted per contract?
4. **Boundaries:** do consumers depend on the provider's internal domain model or private database?
5. **Reliability:** do timeouts, retries, duplicates, eventual consistency, and compensations have clear owners?
6. **People:** are contract owners, reviewers, and on-call responders identified?
7. **Evolution:** when schemas or semantics change, do existing consumers have a safe migration path?

A useful Context Map answers these questions through **explicit edges, notes, and concrete contracts**, rather than hand-waving "the teams will coordinate".

## 19. Conclusion

A **Bounded Context** defines where a business model holds consistent meaning. A **Context Map** shows what contexts exchange, who is upstream/downstream, and how their collaboration should be structured. **Owning teams** turn conceptual boundaries into real decision authority, contract commitments, and operational accountability.

In Microservices architecture, a box diagram showing Order, Payment, Inventory, and Shipping is only the starting line. Design becomes dependable when each team knows precisely **which truth it owns, which contracts it provides, whom it depends on, and how it must respond when neighboring contexts change or fail**.
