# Designing Initial Boundaries and a Practical Validation Plan

> **Topic:** Software Architecture → System Architecture → Microservices  
> **Group:** Business Decomposition

## Learning Objectives

After this lesson, learners will be able to:

- Propose **initial service boundaries** grounded in business capabilities, rules, data, change flows, and operational needs, rather than slicing by database tables or technical layers.
- Distinguish **bounded context**, **aggregate**, **module**, and **independently deployable microservice**; understand when to keep components together and when extraction is justified.
- Draft a design outline covering **data ownership**, **contracts**, **inter-service flows**, **business invariants**, and accepted dependencies.
- Document explicit **architectural hypotheses**, risks, falsification criteria, and evidence-gathering plans instead of treating initial diagrams as immutable answers.
- Design an actionable validation loop: baseline, observation, small experiment, measurement, and decision to keep, split, merge, or reshape boundaries.
- Spot signs of over-fragmentation, tight coupling, and overlapping data ownership, and build an evolutionary path with safe rollback.

## 1. The Problem: Start with Business Capabilities, Not Service Names

Suppose an e-commerce platform must allow:

1. Users to browse products, active prices, and purchasable quantities.
2. Users to place orders with multiple line items.
3. The system to compute payable totals, apply promotions, and determine shipping rules.
4. The system to reserve inventory to prevent overselling.
5. Users to pay through an external payment gateway.
6. The system to confirm orders, prepare shipments, and report status.
7. Staff to process cancellations, refunds, returns, and reconciliation.

A hasty split creates `ProductService`, `PriceService`, `DiscountService`, `CartService`, `OrderService`, `OrderItemService`, `PaymentService`, `PaymentStatusService`, `EmailService`, and so on simply because the requirements list many nouns. Another approach turns every database table into a service. Both skip the essentials: **which rules must stay consistent together, who holds decision authority, and which parts genuinely need independent evolution**.

Initial boundary design is an **evidence-informed model**, typically built from domain knowledge and technical hypotheses not yet fully verified. Make it concrete enough to implement or pilot while remaining ready to adjust as evidence arrives.

### 1.1. What Specifically Is a "Boundary"?

A good boundary answers:

- **Responsibility:** Which business capabilities live inside? What is explicitly out of scope?
- **Rules:** Which component owns rules, invariants, and final decisions?
- **Data:** Who is the source of truth and write owner? How may external callers read?
- **Contracts:** Which operations and events are published? What are their business semantics?
- **Deployment:** How is the component built, deployed, scaled, rolled back, and monitored?
- **Operations:** Which team receives alerts, handles incidents, and owns service quality?

For example, Inventory owns determining **whether stock can still be held**. Order may request a reservation, but must never directly mutate Inventory's `available_quantity` column "to save an API call". Separating decision authority protects sales invariants.

### 1.2. Logical Boundaries Do Not Always Equal Physical Services

- **Business capability:** an ability like order management or inventory management.
- **Bounded context (DDD):** a scope within which domain terms and models hold consistent meaning. The word "Product" carries different details across Catalog, Inventory, and Pricing.
- **Aggregate (DDD):** a cluster of objects forming a transactional consistency boundary; e.g., an `Order` and its `OrderLine`s may belong to one aggregate depending on rules.
- **Module:** a source-code boundary enforceable via packages and internal APIs without requiring network hops.
- **Microservice:** a unit providing capabilities with a relatively independent deployment lifecycle, communicating via contracts.

There is no fixed formula like "one aggregate = one microservice" or "one bounded context = one repository". A bounded context may be served by one service; a service may group multiple related modules/contexts when splitting overhead isn't justified yet. Conversely, a large context may run across multiple services given clear justification and consistent ownership.

## 2. Inputs to Gather Before Drawing Boundaries

Do not rely solely on org charts or current database schemas as proof. Start with these sources of insight:

| Insight source | Questions | Desired output |
| --- | --- | --- |
| **Business flows** | How do ordering, cancellation, payment, and refunds actually happen? | Timelines and business decisions. |
| **Business language** | Do teams use words like "order", "price", and "reserved" with the same meaning? | Glossary and semantic divergences. |
| **Invariants** | Which conditions must never break even under failure? | Invariant list and owners. |
| **Data** | Who creates, updates, and reads each dataset? | Data ownership map. |
| **Product changes** | Which features routinely change inside the same ticket/release? | Change coupling map. |
| **Operational load** | Where do traffic, SLOs, or storage patterns diverge? | Load and latency baselines. |
| **Teams** | Who owns business capabilities, runs on-call, and approves releases? | Ownership and delivery capacity. |
| **External integrations** | What contracts and limits do gateways, carriers, and email providers impose? | Dependency and risk register. |
| **Past incidents** | Which changes triggered outages, deadlocks, or lockstep deploys? | Evidence of coupling and failure modes. |

Early on, many systems lack complete metrics. Record **data missing** and plan instrumentation or interviews rather than confidently claiming two parts "need independent scaling" without ever measuring load.

### 2.1. Mining Flows Through Workshops

Use **event storming** or domain discovery workshops:

1. List business events in the past tense: `OrderPlaced`, `StockReserved`, `PaymentSucceeded`, `OrderCancelled`.
2. Arrange them chronologically for main scenarios and exceptions.
3. Add commands, actors, policies, rules, deadlines, and verification steps.
4. Locate spots where multiple terms or responsibilities collide; flag conditions requiring atomic transactions.
5. Group cohesive behaviors into **candidate clusters**, without prematurely naming services.
6. Pinpoint where teams attach different meanings to the same word—these signal bounded contexts.
7. Log unresolved debates as hypotheses or questions requiring measurement.

A simple business flow might look like:

~~~text
Customer selects items
    |
    v
PlaceOrder command
    |
    v
OrderPlaced event
    |
    +--> ReserveStock command --> StockReserved | StockRejected
    |
    +--> RequestPayment -------> PaymentSucceeded | PaymentFailed
    |
    v
OrderConfirmed | OrderCancelled | OrderAwaitingReview
~~~

This diagram illustrates **business actions and events**, not a claim that each box is a microservice, nor enough to finalize payment handling or exact ordering. The design must go on to clarify who owns each decision.

### 2.2. Distinguishing Events from Intent

- **Command:** asks a component to perform work, e.g., `ReserveStock(orderId, items)`.
- **Domain event:** announces a business event that already occurred, e.g., `StockReserved`.
- **Query:** requests data, e.g., `GetAvailableStock(sku)`.

Event names must reflect committed facts. `OrderConfirmed` should fire only once "confirmed" status is genuinely achieved per contract—never reuse that name to mean "confirmation request received".

## 3. Identifying Points That Must Remain Consistent Inside One Boundary

A strong criterion for setting boundaries is **business invariants**. An invariant is a condition that must hold when a transaction finishes, even under concurrent requests.

Examples:

- In Inventory, total active reservations must not exceed sellable stock unless business rules explicitly enable backorders.
- In Order, order status and transition history cannot contradict; cancelled orders do not advance to shipping without a defined recovery workflow.
- In Payment, one logical payment attempt must never trigger duplicate charges for the same intent on retries.
- In Pricing, price calculation rules and locked amount snapshots at validity time stay consistent with the sales contract.

When two mutations **must commit atomically** to uphold an invariant, splitting them across two databases/services creates distributed transaction headaches. Whenever feasible, keep invariants inside one aggregate or service controlled by local transactions.

Not all data in a single workflow needs the same transaction. Sending a confirmation email after order confirmation can run asynchronously, whereas updating reserved quantities must be protected immediately by Inventory where stock data lives.

### 3.1. Three Questions per Invariant

1. **Who is the owner?** E.g., only Inventory decides whether reservation succeeds.
2. **How strong must consistency be?** Preventing overselling may require synchronous control inside Inventory; catalog stock counts shown on listing pages may lag a few seconds if product requirements allow.
3. **What if two steps do not finish together?** Order may sit in `PENDING_STOCK`; define deadlines, retries, or compensations accordingly.

Choose boundaries by semantics and required consistency, not solely by where columns currently sit.

## 4. Designing Candidate Boundaries for the E-Commerce Example

After domain discovery, propose candidates like those below. Treat this as a **hypothetical proposal to validate**, not a standard blueprint for every platform.

| Candidate | Responsibilities and decision authority | Owned data sources | Representative contracts |
| --- | --- | --- | --- |
| **Catalog** | Product descriptions, categories, merchandising visibility | Product metadata, categories | `GetProduct`, `ProductPublished` |
| **Order** | Order lifecycle, line snapshots, cancellations/transitions | `Order`, `OrderLine`, `OrderHistory` | `PlaceOrder`, `GetOrder`, `OrderPlaced` |
| **Inventory** | Available stock, reservations/releases, anti-oversell rules | `Stock`, `StockReservation` | `ReserveStock`, `ReleaseStock`, `StockReserved` |
| **Payment** | Payment attempts, gateway integration, verification, refunds | `PaymentAttempt`, `Transaction` | `RequestPayment`, `GetPayment`, `PaymentSucceeded` |
| **Fulfillment** | Picking, packing, shipping, logistics partners | `FulfillmentJob`, `Shipment` | `RequestFulfillment`, `ShipmentDispatched` |
| **Notification** | Email/SMS/push delivery channels on request | `DeliveryAttempt`, related templates | `SendNotification`, `NotificationDelivered` |

Capabilities such as **Pricing/Promotion**, **Cart**, or **Customer** may start as modules inside the current app, distinct bounded contexts, or later standalone services. Do not extract them prematurely without clear differences in decision authority, change cadence, scaling needs, or operations.

### 4.1. Boundaries to Discuss Upfront

**Order ↔ Inventory:** Order knows what the customer wants to buy; Inventory knows what can be reserved. If Order merely checks a stock count from Catalog and confirms immediately, concurrent checkouts risk overselling. Inventory should own committing reservations.

**Order ↔ Payment:** Order manages order status; Payment manages payment attempts and gateway communication. A Payment timeout does not automatically mean the transaction failed. Contracts need `operationId`, idempotency, and outcome lookup.

**Catalog ↔ Pricing:** Product descriptions and pricing rules may belong to different teams, yet if every price tweak alters product records in a shared transaction, re-examine the boundary. Extracting Pricing makes sense only when capabilities, ownership, and change cycles genuinely diverge.

**Order ↔ Fulfillment:** Order confirms purchase intent; Fulfillment executes packing and delivery. Transit updates may arrive late; Order should store only summary statuses or projections rather than mutating logistics operations directly.

**Order ↔ Notification:** Sending emails must never block order-confirmation commits. If email fails, confirmed orders must remain intact; retries should run idempotently with proper observability.

### 4.2. Data Ownership: Single-Writer Model

Minimal ownership layout:

~~~text
Order DB                     Inventory DB                Payment DB
---------------------        ----------------------      ------------------------
orders                       stock_items                 payment_attempts
order_lines                  stock_reservations          gateway_transactions
order_status_history         reservation_history         refund_requests
order_outbox                 inventory_outbox            payment_outbox

Order writes order_*         Inventory writes stock_*    Payment writes payment_*
No direct writes to          No direct writes to         No direct writes to
inventory/payment            order/payment               order/inventory
~~~

A single physical database may be shared initially due to infrastructure constraints, yet **schema/table-level ownership and write controls** remain essential. Giving services separate processes while letting every service read/write shared tables creates no trustworthy data boundary.

**Snapshots and read models** do not transfer master ownership: Order stores `priceAtCheckout` in `OrderLine` to preserve transaction history without becoming source of truth for active price lists. Catalog may cache `stockAvailabilitySnapshot` for fast display while Inventory stays the owner of reservations.

## 5. Drawing a Context Map and Accepted Dependencies

A simple dependency map for ordering:

~~~text
                            +------------------+
                            |      Client      |
                            +---------+--------+
                                      |
                                      v
                               +------+------+
                               |    Order    |
                               +---+-----+---+
                                   |     |
                  ReserveStock     |     | RequestPayment
                                   v     v
                             +-----------+   +-----------+
                             | Inventory |   |  Payment  |
                             +-----------+   +-----+-----+
                                                    |
                                                    v
                                             External Gateway

              OrderConfirmed -> Fulfillment
              OrderConfirmed -> Notification
              Catalog/Stock -> Read models (contract-only)
~~~

Edges require far more detail than arrow names:

| From → To | Interaction style | Required certainty | Failure handling |
| --- | --- | --- | --- |
| Client → Order | HTTP command | Know request accepted and get `orderId` | Idempotency for `PlaceOrder`; status lookup |
| Order → Inventory | Command/response or async command | Know reservation accepted or rejected | Timeout → check reservation by `operationId` |
| Order → Payment | Command/async workflow | Prevent duplicate charges; know final outcome | Safe retries, webhooks, reconciliation |
| Order → Fulfillment | Event/command | Execute only when order qualifies | Outbox, idempotent consumption |
| Order → Notification | Event | Never block order commit | Bounded retries, delivery log |
| Order → Catalog | Query or snapshot | Product/price data matches business policy | Policy-based cache/snapshot; avoid deep chains |

An arrow does not automatically prescribe REST. Choosing synchronous versus asynchronous depends on semantics, deadlines, consistency needs, fault tolerance, and operational complexity.

### 5.1. Contracts Are Usage Boundaries, Not Just Endpoints

A contract must clarify:

- Which operations callers may invoke and what business meaning they carry?
- Input/output schemas or event payloads, versions, and business constraints?
- How success, business rejections, and indeterminate results are represented?
- On timeout, may consumers retry? Is an idempotency key supported?
- What ordering, delivery, completion time, or deadline guarantees apply?
- Who is authorized to call, under what rate limits and security policies?
- When contracts evolve, how do old and new consumers coexist?

Illustrative Inventory example:

~~~http
POST /v1/reservations
Idempotency-Key: order-1001-reservation-v1
Content-Type: application/json

{
  "orderId": "order-1001",
  "items": [
    {"sku": "book-01", "quantity": 2}
  ]
}
~~~

Suppose Inventory reserves immediately:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res-91

{
  "reservationId": "res-91",
  "orderId": "order-1001",
  "status": "RESERVED"
}
~~~

If immediate verification is impossible, the contract can return `202 Accepted` with an `operationId` and status-query endpoint. **`201`/`202` are merely examples chosen to match defined semantics**, not mandatory across every system.

Contracts must never expose Inventory's private classes or tables. Consumers only need to know how to request a reservation and verify the outcome.

## 6. Trade-Offs: Cohesion, Coupling, Change, and Operability

There is no universally "correct" microservice count. Boundaries balance **cohesion inside a boundary** against **coupling between boundaries**.

### 6.1. Signs Favoring Keeping Together

- Rules change together for the same business requirement.
- An invariant needs a local transaction and becomes fragile if split.
- Two parts almost always call each other synchronously for small actions.
- Data updates atomically and shares deep domain structure.
- Both share one owning team, release cycle, and load profile with no compelling reason to split.
- Splitting would merely add serialization, network, contract, and operational overhead.

For example, turning `OrderHeader` and `OrderLine` into two services forces a single order creation across multiple transactions and contracts even though both belong to one lifecycle aggregate.

### 6.2. Signs Favoring Extraction

- Distinct domain model/language and crisp decision authority.
- Relatively independent change cadence, release schedule, or owner.
- Invariants stay protected inside each boundary; inter-boundary contracts are clean.
- Significantly different resource profiles benefiting from independent scaling.
- Specialized dependencies like payment gateways needing isolation for security, faults, and compliance.
- Data and contracts can migrate incrementally without forcing lockstep consumer updates.
- Operational readiness to deploy, monitor, go on-call, roll back, and manage incidents independently.

For instance, Payment is a strong extraction candidate if it manages multiple gateways, complex retry/reconciliation logic, strict security scope, and stable contracts. Yet in a very small app, it can begin as a Payment module with clean interfaces inside a modular monolith.

### 6.3. Preliminary Evaluation Matrix

Do not treat scores as an "auto-select service algorithm". Use this matrix to structure team discussions:

| Criterion | Evidence-seeking question | If split, what are the pros/cons? |
| --- | --- | --- |
| **Business cohesion** | Do rules serve a shared business goal? | Splitting prematurely fragments invariants. |
| **Change coupling** | Over the past 3–6 months, how often did both change in the same ticket/commit? | Frequent co-changes increase release coordination. |
| **Data ownership** | Can one clear write owner be established? | Overlapping ownership leads to a distributed monolith. |
| **Consistency** | How many invariants demand shared transactions? | Cross-service transactions add workflows and compensation. |
| **Runtime needs** | Do CPU, I/O, traffic bursts, and SLOs differ? | Splitting enables independent scaling at the cost of network hops. |
| **Team autonomy** | Which team truly owns deployments and on-call? | Splitting without clear ownership multiplies burden. |
| **Contract maturity** | Can contracts be stated independently of implementation? | Immature contracts break easily as the domain shifts. |
| **Failure isolation** | If one part fails, can others degrade safely? | Good boundaries isolate faults; deep call chains still propagate failures. |
| **Security/compliance** | Does sensitive data or access need strict isolation? | Justifies separate boundaries and tighter auditing. |

Mark each cell with one of three evidence states: **measured data**, **hypothesis**, or **unknown**. Never grade everything "pass" out of a bias toward Microservices.

## 7. Drafting the Initial Boundary Outline

A boundary proposal must be concrete enough for other teams to critique. Use this template directly in workshops or Architecture Decision Records (ADRs).

### 7.1. Boundary Canvas

~~~markdown
# Candidate Boundary: Inventory

## Purpose
Manage available quantities and reservations to fulfill delivery commitments.

## In Scope
- Record business-driven stock changes.
- Check and reserve stock for requests.
- Release reservations under explicit conditions.
- Provide reservation outcomes and related history.

## Out of Scope
- Creating and confirming orders.
- Calculating payable totals.
- Capturing or refunding payments.
- Composing customer notification emails.

## Invariants
- Never allow valid active reservations to exceed reservable stock,
  unless backorder rules are explicitly enabled.

## Data Ownership
- stock_items
- stock_reservations
- reservation_history

## Proposed Contracts
- ReserveStock(orderId, items, operationId)
- ReleaseStock(reservationId, operationId)
- GetReservation(operationId)
- StockReserved / StockRejected

## Dependencies
- Order sends commands and consumes outcomes.
- Warehouse systems sync physical counts via a dedicated contract.

## Hypotheses
- Reservation is a distinct capability with independent concurrency rules.
- Isolating Inventory cuts cross-module writes to stock records.

## Risks
- Network timeouts leave reservation outcomes indeterminate.
- Orders and reservations can briefly diverge in state.

## Mitigations
- Idempotency and status lookup by operationId.
- Outbox and reconciliation for cross-boundary workflows.
- Latency and error monitoring between Order and Inventory.

## Missing Evidence
- Frequency of co-changes between reservation rules and Order.
- Warehouse latency and lock contention at peak load.
- Current inventory discrepancy incidents and team ownership.

## Tentative Decision
- Maintain a strict module first, or extract into a service after piloting.
~~~

A Boundary Canvas adds no value if it lists API names without responsibilities and data. Sections like "Out of Scope", "Invariants", "Risks", and "Missing Evidence" curb uncontrolled scope creep.

### 7.2. Decision Authority Map

A practical ownership table identifies **one final accountable person/team** per major business decision.

| Decision | Logic owner | Information providers | Evidence/contract |
| --- | --- | --- | --- |
| Order validly created | Order | Catalog, Pricing, Customer depending on design | `OrderCreated`, order snapshot |
| Sufficient stock to hold | Inventory | Order supplies line items | Reservation result |
| Transaction amount sent to gateway | Payment executes confirmed amount | Order/Pricing produces valid total | `PaymentAttempt`, order reference |
| Payment succeeded | Payment | Gateway/reconciliation | Payment status, event |
| Order fully confirmed | Order | Inventory, Payment | Satisfied precondition outcomes |
| Order physically delivered | Fulfillment | Shipping carriers | Delivery proof, shipment event |
| Notification delivered | Notification | Business events | `DeliveryAttempt` result |

"Owner" here means **owner of truth/decision**. Other services may store local copies for querying and display, while documenting update sources and acceptable staleness.

## 8. Designing "Seams" for Potential Future Extraction

When evidence does not yet justify operating multiple microservices, begin with a **modular monolith** featuring clear code and data boundaries. This keeps modules inside one deployment unit while enforcing ownership via interfaces and dependency checks.

Illustrative logical structure:

~~~text
commerce-app/
  order/
    api/
    application/
    domain/
    persistence/
  inventory/
    api/
    application/
    domain/
    persistence/
  payment/
    api/
    application/
    domain/
    persistence/
  integration/
    event-publication/
~~~

Folder names are illustrative. What matters is that **Order code never calls Inventory's private repositories directly**. Order depends strictly on Inventory's public interfaces/ports. Once extracting processes becomes worthwhile, swap the in-process adapter for a REST/messaging client while keeping contract semantics intact, alongside thorough migration and testing.

### 8.1. Preparation Steps Before Splitting

- Define boundary APIs/module interfaces with reasonably stable schemas.
- Enforce data ownership; eliminate cross-module table access.
- Keep internal domain models isolated rather than sharing a "common domain model" that forces lockstep edits.
- Define idempotency and async states for operations with side effects.
- Instrument logical call paths with tracing and metrics early.
- Define deploy/rollback mechanics and data migration plans for extraction.
- Keep a decision log: why you split or did not split yet, and triggers to revisit.

Never assume every module must eventually become a standalone service. Some modules rightly stay co-located long-term when that proves to be the best deployment boundary.

## 9. Practical Validation Plan: From Hypothesis to Decision

Diagrams represent intent. To validate them, translate intent into **falsifiable hypotheses** and **observable metrics**.

Vague example:

> "Splitting Inventory into its own service will be better."

Concrete example:

> "If Inventory holds exclusive write control over reservations behind an explicit interface, stock-rule changes can deploy without synchronizing Order releases in most cases; meanwhile, order-creation failures due to stock holds and Inventory call latency stay within agreed budgets."

A solid hypothesis specifies:

1. **Scope of intervention:** modify only the relevant boundary and targeted traffic slice.
2. **Expected behavior:** reduced release coordination, better fault isolation, or independent scaling.
3. **Evidence to collect:** change history, deployment logs, traces, latency/error metrics, incidents, workflow correctness.
4. **Success criteria:** thresholds acceptable to business and operations teams.
5. **Falsification criteria:** signals showing benefits failed to materialize or costs exceeded budgets.
6. **Reversal path:** revert to a shared module, revise contracts, or reassign data ownership.

### 9.1. Hypotheses per Candidate Boundary

| Hypothesis | How to validate | Signal to keep/split/adjust |
| --- | --- | --- |
| Order and Inventory change at different cadences | Inspect tickets, commits, deploy history, and team interviews | If constant joint edits persist, revisit contracts and scope. |
| Inventory needs different scaling from Order | Measure throughput, CPU, lock waits, queue depth at peak | If shared resources remain the bottleneck, splitting processes may not help. |
| Payment should isolate gateway faults | Inject timeouts in payment adapter; observe Order latency | If Orders block en masse, redesign communication, deadlines, and state handling. |
| Notification can run asynchronously | Disable email provider; place orders and inspect outcomes | If orders remain accurate and emails retry cleanly, boundary holds. |
| Data ownership reduces deploy bugs | Track cross-boundary table access and data incidents | If shared writes persist, ownership goal isn't met. |
| Some capabilities should merge | Audit sync call chains and coordinated releases | If user requests hop across multiple services to uphold one invariant, consider merging. |

### 9.2. Establish a Baseline Before Changing Anything

Post-split metrics mean little without a baseline. Capture figures over a representative window covering normal and peak load:

- **Lead time for change:** code-ready to live in production.
- **Deployment frequency and coordinated deployments:** release rate and how often multiple units must deploy together.
- **Change failure rate/rollbacks:** changes causing defects per internal definition.
- **Incident isolation:** does an outage in one capability disrupt unrelated features?
- **Latency per call path:** P50/P95/P99, network hops, retries, timeouts.
- **Throughput and resources:** RPS, queue lag, CPU, memory, DB pool, lock contention.
- **Business correctness:** orders lacking reservations, unreconciled payments, stuck workflows past deadlines.
- **Operational cost:** dashboards, alerts, on-call pages, infrastructure, and support hours.
- **Team ownership:** handoff steps, teams involved per change, and review wait times.

There is no universal bar like "P95 under X ms means Microservices succeeded". SLOs depend on product expectations and real capacity; distinguish **measured baselines** from **experimental targets**.

### 9.3. Sample Controlled Experiments

| ID | Question | Controlled test | Primary metrics | Stop/rollback trigger |
| --- | --- | --- | --- | --- |
| E1 | Does isolated Inventory cut data coupling? | Block direct Order writes to stock; enforce interface calls | Cross-writes, reservation errors, cross-team edits | Invariants break or lockstep deploys persist |
| E2 | When Payment stalls, does Order respond semantically cleanly? | Inject timeouts in payment adapter in staging | Reconciled `UNKNOWN` rate, duplicate charges, Order latency | Duplicate charges or lost payment tracking |
| E3 | Do Notification failures affect ordering? | Disable email provider while placing orders | Order success rate, retry backlog | Email failure unintentionally rolls back order transactions |
| E4 | Does splitting Inventory scale independently? | Run identical load profile comparing module vs. service | Throughput, P95, CPU, DB locks, cost | Correctness bugs or total cost exceeds budget |
| E5 | Do contracts survive skewed-version rollouts? | Run newer provider against older consumer | Contract tests, deserialization errors, error rate | Older consumer breaks incompatibly |

Every experiment must specify dataset, environment, workload, and potential noise. Comparing two topologies under mismatched resources, traffic, or test conditions invites false conclusions.

## 10. Multi-Layer Validation: Domain, Contract, Runtime, and Organization

### 10.1. Validating Domain Correctness

Turn invariants into automated test scenarios:

- Concurrent requests reserving the same SKU never exceed stock per policy.
- Sending `ReserveStock` twice with identical `orderId` and `operationId` creates no duplicate reservation effects.
- Payment committing while its response drops never causes Order to initiate a second charge.
- A `CANCELLED` order cannot be pushed back to `CONFIRMED` by a stale event.
- Inventory releases reservations on cancellation per policy without double-releasing and skewing counts.
- Locked price snapshots on confirmed orders remain untouched when active price lists change.

Test via local transactions, integration suites, and fault injection; happy-path testing alone never proves a boundary operates safely.

### 10.2. Validating Contracts

Techniques to apply:

- **OpenAPI/schema validation:** verify request/response shapes.
- **Consumer-driven contract tests:** lock down expectations consumers rely on.
- **Schema compatibility checks:** validate event edits, required fields, and versions.
- **Mixed-version tests:** run new providers alongside old consumers during rollouts.
- **Behavioral tests:** verify business semantics, idempotency, error paths, and indeterminate states.

Valid schema syntax never guarantees semantic compatibility. Redefining `status=PENDING` from "reserving stock" to "paid, awaiting dispatch" breaks consumers even while JSON schemas validate cleanly.

### 10.3. Validating Fault Tolerance

Scenarios to test:

| Scenario | What to observe |
| --- | --- |
| Kill one Inventory instance | How do remaining instances and load balancers respond? |
| Sever Order ↔ Inventory connectivity | Are timeouts, retries, and order states clear? |
| Payment commits then drops response | Does reconciliation recover without duplicate charges? |
| Message broker outage | Does outbox preserve events, and does backlog drain after recovery? |
| Duplicate or late messages | Does the state machine preserve invariants without backward transitions? |
| Slow database | How do pool exhaustion, cascading timeouts, and upstream protections behave? |
| Skewed rolling deployment | Do contracts stay compatible across the rollout window? |

Never inject destructive faults directly into production without controls and approved blast radius. Begin in staging matching production topology, semantics, and load, then expand cautiously via controlled rollout policies.

### 10.4. Validating Team Autonomy

Microservices are expected to lower coordination overhead across distinct capabilities. Check reality:

- Does an Inventory change require merging PRs across multiple codebases?
- Must Order freeze releases while Inventory deploys?
- Can Inventory roll back without forcing Order to roll back too?
- Who gets paged and who holds permission to fix data during incidents?
- Are APIs/schemas stable enough for teams to work in parallel?

If the real answers boil down to "everything requires joint coordination", the system may still be a **distributed monolith** despite running many containers.

## 11. Practical Feedback Loop: Measure, Compare, Decide, and Update

Boundary proposals should iterate cyclically:

~~~text
Understand business domain
      |
      v
Draft boundaries + ownership + contracts
      |
      v
Record hypotheses and falsification criteria
      |
      v
Gather baseline / add instrumentation
      |
      v
Run small controlled experiment
      |
      v
Measure correctness + operations + change speed
      |
      +----> Data supports -------> Keep / expand step by step
      |
      +----> Data refutes --------> Adjust boundary / merge / defer split
      |
      v
Update ADRs, context map, and backlog
~~~

### 11.1. Rely on Observable Signals Over Gut Feel

Example findings after piloting Payment extraction:

- Gateway timeouts are isolated much more cleanly.
- Order latency shifted due to an added network hop and async states.
- More operations sit in `VERIFYING` whenever webhooks lag.
- Payments can ship new connectors without coordinating Order releases.
- Yet customer support tools must now handle and explain "verifying" states.

Evaluate **holistic benefits and costs**, including product UX impact. Independent deployment alone falls short if users hit stuck payments or support cannot reconcile cases.

### 11.2. Three Decisions After Piloting

**Keep the boundary:** when ownership is crisp, contracts stay stable, invariants hold, and operational/product gains appear.

**Reshape the boundary:** when scope is too broad or narrow, terminology clashes, or data coupling causes changes to keep spilling over. Shift a policy, aggregate, or write privilege to a better-fitting owner.

**Defer splitting or merge back:** when networking, deployment, observability, and coordination costs exceed autonomy benefits; a modular monolith or fewer services may perform better.

Never view "merging back" as architectural failure. Boundaries exist to serve product needs: accuracy, change speed, and sustainable operations.

## 12. Incremental Migration Strategy with Controlled Risk

In live systems, migrating from legacy modules/tables to new services requires phased execution. A typical plan:

### Phase 0 — Establish Baseline and Ownership

- Inventory existing features, data flows, consumers, and APIs.
- Locate shared writes and multi-table transactions.
- Capture baselines for load, errors, latency, releases, and business invariants.
- Write an ADR documenting candidate boundaries, scope, hypotheses, and rollback path.

### Phase 1 — Enforce Boundaries in Code

- Restrict access to private modules; route interactions through explicit interfaces.
- Define contracts and operation IDs prior to separating processes.
- Test invariants and idempotent duplicate handling.
- Instrument call paths, timeouts, and abnormal states.

This phase can keep one process/deployment, letting you measure business coupling before paying network overhead.

### Phase 2 — Transfer Data Ownership

- Designate the authoritative write owner per dataset.
- Design read synchronization or data migration if needed.
- Keep existing consumers working during transition.
- Pick a strategy to avoid dual writes: outbox, CDC, or appropriate adapters per real constraints.
- Define data reconciliation and drift-detection procedures.

Uncoordinated **dual writes** without atomic transactions lose synchronization if a service crashes between writes. If temporary dual writes are unavoidable during migration, enforce strict verification, conflict resolution, and rollback rules.

### Phase 3 — Extract Runtime in a Narrow Scope

- Deploy the candidate service with health/readiness probes, logs, traces, dashboards, and alerts.
- Run shadow reads or mirrored traffic safely: test paths **must never trigger real side effects such as charging cards**.
- Route a rollback-safe subset of operations/traffic to the new path.
- Monitor latency, errors, invariants, retries, and downstream effects.
- Maintain contract compatibility while old and new versions coexist.

### Phase 4 — Expand and Decommission Legacy Paths

- Increase traffic only after correctness and operational thresholds pass.
- Verify consumers have migrated and in-flight legacy records are drained.
- Remove legacy write paths and APIs once zero dependents remain.
- Update ownership diagrams, ADRs, runbooks, and recovery guides.
- Continue watching edge cases such as refunds, post-payment cancellations, peak spikes, and periodic incidents.

### 12.1. Example Extraction via the Strangler Pattern

Instead of rewriting the whole system at once:

~~~text
Client → Routing Facade
           |
           +-- Legacy path: Monolith (unextracted capabilities)
           |
           +-- New path: Inventory API
                              |
                              +-- Inventory-owned storage
~~~

Initially, a subset of requests routes to the new Inventory API. Legacy callers use an adapter invoking Inventory instead of mutating stock tables directly. Once proven, expand coverage gradually.

Crucially, **only one place holds final write authority at any point in time**, unless migration tooling explicitly manages parallel state and reconciliation. Two systems claiming to be "source of truth" without arbitration rules create hard-to-recover corruption.

## 13. Choosing Synchronous vs. Asynchronous per Boundary

Each cross-boundary relationship chooses communication by requirements:

| Question | Favors synchronous | Favors asynchronous |
| --- | --- | --- |
| Does the caller need the result immediately to proceed? | Usually appropriate if latency budget fits | Fits if `PENDING` states and later completion are viable |
| Can the dependency stall or suffer long outages? | Needs strict timeouts and clear degradation | Can durably queue work and retry later |
| Does the flow span multiple steps, timeouts, and compensations? | Simpler only when very short and reliable | Workflows/sagas often recover better when designed cleanly |
| Do users expect instant feedback? | Return sync result when verified | Return `202`/`operationId` and update asynchronously |
| Are strict ordering guarantees needed? | Easier to reason per request | Must design partition keys/sequences/idempotency |

Async does not make a system resilient automatically; it trades synchronous blocking for queue, consumer, ordering, deduplication, and workflow-tracking complexity. Sync is not inherently bad; a fast query guarded by deadlines and sound SLAs can be completely appropriate.

### 13.1. Example Indeterminate Failure When Splitting Boundaries

~~~text
t0 Order sends ReserveStock(operationId=R1)
t1 Inventory receives and commits reservation
t2 Response drops on the network
t3 Order times out, sets state UNKNOWN
t4 Order queries GetReservation(R1)
t5 Inventory returns RESERVED
t6 Order proceeds to RequestPayment
~~~

When evaluating whether to split Inventory into a service, count this mechanism as **part of boundary cost**. If the business workflow lacks room for `UNKNOWN` states and `R1` lookups, the initial design is not ready for network faults.

## 14. Anti-Patterns to Avoid

### 14.1. Turning Every Table or CRUD Endpoint into a Service

For instance, `OrderService`, `OrderLineService`, and `OrderStatusService` solely because three tables exist. Creating an order then makes constant network calls to uphold one invariant, inflating transactional complexity for minimal autonomy.

**Remedy:** organize around decision authority and business lifecycles; keep the `Order` aggregate and closely tied rules together.

### 14.2. Shared Database with Multiple Writers

Two services mutating the `stock` table blurs ownership, forces synchronized schema deploys, and obscures accountability during stock drift.

**Remedy:** consolidate writes under one owner; expose contracts or synchronized projections for others.

### 14.3. Bloated Shared Domain Library

Multiple services share a library holding internal entities, rules, and models. Every tweak demands lockstep version upgrades, creating code-level coupling.

**Remedy:** share only minimal technical utilities or carefully governed contract schemas; keep internal domain models scoped per bounded context and map at boundaries.

### 14.4. Overly Long Synchronous Request Chains

~~~text
Gateway → A → B → C → D → E → DB
~~~

One slow link stalls or fails the whole request; multi-layer retries amplify load. If a chain repeats frequently for small actions, re-evaluate boundaries, contracts, or processing models.

**Remedy:** inspect traces, isolate steps truly needing synchronicity, merge shared-invariant pieces, or shift long workflows to stateful async execution.

### 14.5. Slicing by Current Org Chart

A "frontend" team runs `FrontendService` and a "database" team runs `DatabaseService`, forcing every business workflow across horizontal dependency layers.

**Remedy:** align with business capabilities and end-to-end ownership; team structure supports domain boundaries rather than replacing them.

### 14.6. Treating Initial Contracts as Permanently Right

Business rules shift, new consumers appear, data scales up, and reality may refute early hypotheses. Publishing unstable contracts prematurely drives change costs up.

**Remedy:** evolve contracts compatibly, version deliberately, log hypotheses, and update ADRs as evidence arrives.

### 14.7. Using "Independent Scaling" as a Default Excuse

Extracting a service adds connections, network hops, deployments, and ops burden. Without clear bottlenecks or divergent load profiles, scaling benefits are pure speculation.

**Remedy:** measure load and saturation. Distinguish application CPU, database locks, I/O, and third-party limits; adding replicas will not fix a shared bottleneck.

### 14.8. Pretty Diagrams Missing Operability

Boxes and arrows exist on slides while nobody owns on-call, trace IDs, outboxes, or stuck-state runbooks.

**Remedy:** every candidate boundary needs an owner, appropriate SLOs, dashboards, alerts, rollback steps, and data-drift remediation policies.

## 15. Actionable Validation Plan Template

Below is a **fillable template** to turn proposals into execution. Numeric thresholds and timelines must derive from real requirements rather than being treated as universal standards.

~~~markdown
# Boundary Validation Plan: Inventory

## Decision to Validate
Should Inventory be extracted from Order into an independently deployed service?

## Context
- Order implements order creation/cancellation rules.
- Inventory holds stock reservation and release rules.
- Independent scaling and release cadence needs are not yet fully verified.

## Hypotheses
H1: Isolating Inventory data lets reservation rules change without modifying Order directly.
H2: Contract-based communication preserves correctness across timeouts and retries.
H3: Added operational cost and latency stay within agreed budgets.

## Baseline to Capture
- Frequency of joint Order + Inventory changes in the same ticket.
- Count of reservation errors and detected oversells.
- Order creation latency under normal and peak load.
- CPU/DB saturation and retry volume.

## Experiments
E1: Revoke direct Inventory writes from Order.
E2: Run contract tests and concurrency tests on ReserveStock.
E3: Inject post-commit reservation timeouts; verify lookup by operationId.
E4: Roll out new provider version alongside older consumer.
E5: Measure latency, errors, and resource usage with the new boundary adapter active.

## Decision Criteria
- Zero violations of reservation invariants.
- Repeated operations produce no duplicate side effects.
- Indeterminate operations are observable and recoverable.
- Latency, operations, and release-coordination impact satisfy agreed SLOs and budgets.

## Stop / Rollback Conditions
- Any oversell or corrupted reservation detected.
- Inability to reconcile order and reservation states.
- Consumer incompatibility or error rate exceeding approved thresholds.
- Unmanageable operations under current on-call/monitoring capacity.

## Deliverable Artifacts
- Boundary Canvas and context map.
- Contracts, schemas, sequence diagrams.
- ADR detailing rationale and considered alternatives.
- Dashboards/traces and before/after metrics report.
- Incident, rollback, and reconciliation playbooks.
~~~

### 15.1. Principles for Setting Thresholds

Validation thresholds must tie back to real system commitments:

- **Correctness:** typically gating—e.g., zero tolerance for duplicate charges or design-induced oversells.
- **Latency:** compare against user-journey SLOs and hop budgets; measure P95/P99 distributions rather than averages alone.
- **Reliability:** track contract success rates, resolved `UNKNOWN` states, and workflow durations.
- **Operations:** include on-call load, incident counts, deployment effort, and infra bills, not merely CPU utilization.
- **Change velocity:** track coordinated deployments, lead time, and post-change incidents over a representative window.

When data is insufficient to decide, **"inconclusive, gather evidence X"** is a valid result. Never force extraction simply because a roadmap says "Microservices".

## 16. Practice Exercises

### Exercise 1 — Choosing Boundaries in a Clinic Booking System

An appointment platform covers doctor profiles, availability, booking, SMS reminders, prepayments, and cancellations. Availability and booking must prevent two patients from claiming the same slot.

**Tasks:**

1. Propose up to three or four candidate boundaries and explain ownership.
2. Identify the invariant requiring protection when two patients book the same slot.
3. Design a contract for slot reservation and handling post-commit timeouts.
4. State at least two hypotheses to validate before splitting physical services.

**Reasoning hint:** booking and slot ownership likely need one shared transactional boundary; SMS delivery can usually run asynchronously. Payment requires verification workflows keyed by `operationId`. Never pick service counts simply by counting nouns.

### Exercise 2 — Assessing an Existing Monolith

A system has three modules: Orders, Stock, and Email. All share one database; Orders directly mutates the `stock` table; an SMTP failure rolls back order-creation transactions.

**Tasks:**

- Diagram current write paths and coupling arrows.
- Design the first step toward clean boundaries without separating processes yet.
- Explain how to move email delivery outside the order-creation transaction.
- Specify tests proving zero oversells and proving email retries never duplicate orders.

**Reasoning hint:** first move stock write authority behind Stock module interfaces; commit orders strictly on Order invariants and emit notification intent via a durable mechanism. Worry about network, messaging, and timeouts only when splitting runtimes later.

### Exercise 3 — Reading Metrics and Making a Decision

During a four-week Inventory extraction pilot, the team observes:

- Inventory change requests require fewer Order edits.
- P95 latency for order placement increased.
- Peak timeout rate rose, while database lock contention dropped.
- Two `UNKNOWN` reservations were resolved via reconciliation.
- Oversell incidents did not increase across executed tests.

**Tasks:** Should you immediately declare "split permanently" or impose further conditions? Build a table of benefits, costs, risks, and additional measurements.

**Reasoning hint:** signals conflict; no single metric settles the decision. Weigh SLO budgets, peak error behavior, traffic representativeness, operational readiness, and ways to reduce latency/timeouts.

### Exercise 4 — Fixing an Unsubstantiated Proposal

A design proposal states: "Split Pricing and Discount because they have two different tables, scale infinitely, and have zero impact on Order."

**Tasks:** Rewrite this into three testable hypotheses and list missing information.

**Reasoning hint:** clarify who decides the final price, promotion invariants, co-change frequency, real load, and how Order locks transaction price snapshots. "Infinite scaling" is not an acceptable engineering hypothesis.

### Exercise 5 — Validating Compatibility During Cutover

Order Service currently calls an in-process `ReserveStock` method. The team plans to migrate to an HTTP Inventory Service via gradual rollout.

**Tasks:** Design the cutover route, idempotency key, `UNKNOWN` state detection, and rollback criteria. Write a test simulating Inventory committing a reservation and losing the response.

**Reasoning hint:** retries of the same operation must never create fresh reservations; look up outcomes by idempotency key/`operationId` and verify final state. Rollback must preserve clear write ownership so neither legacy nor new paths mutate stock simultaneously without coordination.

## 17. Working Checklist for a Boundary Proposal

This checklist supports **design before building**, exposing missing decisions—it is not an automatic certification that an architecture is sound.

- [ ] Business capabilities and explicit out-of-scope items are documented.
- [ ] Key terms are defined within bounded contexts.
- [ ] Business invariants and enforcement locations are specified.
- [ ] Data owners and write paths are explicitly assigned.
- [ ] Consumers, producers, and core contracts are listed.
- [ ] Sequences exist for happy paths and major failure branches.
- [ ] Timeouts, retries/idempotency, indeterminate states, and reconciliation are designed where needed.
- [ ] Change coupling, load, deployment, and operational details are gathered.
- [ ] Hypotheses, missing evidence, and measurement plans are documented.
- [ ] Validation covers a small controlled pilot, stop conditions, and rollback paths.
- [ ] An ADR records rationale for keeping/splitting/merging boundaries and revisit triggers.
- [ ] Operational owners, logging, tracing, metrics, and recovery runbooks are ready.

If you cannot answer these points, a diagram filled with service boxes is not ready for safe implementation.

## 18. Key Takeaways

**Designing initial boundaries means designing decision authority and changeability first, and process counts second.** Start with business flows, language, invariants, data ownership, and contracts. Keep rules needing mutual consistency close together; split only when independent responsibility is clear and payoff is demonstrated.

For every candidate boundary, document:

1. **Why propose this boundary?** Capabilities, invariants, data, and consumers.
2. **What could invalidate the proposal?** Shared writes, excessive co-changes, latency, cross-service outages, and blurred ownership.
3. **How will we validate it?** Baselines, correctness tests, fault injection, load tests, contract compatibility, deployment, and operational metrics.
4. **What if evidence refutes it?** Adjust scope, merge back, defer extraction, or keep clean modules with explicit contracts.

The target outcome is not "having split lots of microservices", but an architecture with **understandable business boundaries, owned data, localized changes, well-isolated faults, and decisions updated continuously by real evidence**.
