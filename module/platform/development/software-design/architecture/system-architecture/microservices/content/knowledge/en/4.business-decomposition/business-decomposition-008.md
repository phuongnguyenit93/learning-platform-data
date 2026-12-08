# Analyzing Data and Transaction Flows to Evaluate Microservice Cut Points

## 1. Objectives and Context

When decomposing a system into microservices, the central question is not "which database table maps to which service?" but **"which business responsibilities can manage their own data, uphold consistency rules, and complete work with minimal reliance on other places?"**

A sound cut point (service boundary) should reflect all three perspectives:

1. **Data flow:** where data originates, who holds write authority, who reads it, how it travels across components, and in what form.
2. **Transaction flow:** which steps a business request executes, which steps must succeed or fail together, and which steps can run asynchronously afterward.
3. **Business boundary:** which parts exhibit relatively independent rules, lifecycles, change rates, and ownership.

Analyzing the first two flows validates boundaries discovered via Domain-Driven Design (DDD), event storming, or existing module maps. It is especially valuable when a system involves many related tables, long-running transactions, multi-step writes, and external integrations.

The desired output is a **map of data/transaction flows accompanied by clear rationale for keeping components together or splitting them**. Component diagrams or entity lists alone rarely suffice for making sound decisions.

## 2. Foundational Concepts to Distinguish

### 2.1. Data Flow

Data flow traces data from its point of origin to where it is consumed:

- **Command / write path:** actions that mutate state, such as creating an order, reserving stock, or issuing a refund.
- **Query / read path:** actions that retrieve, aggregate, or display data; often permitted to use replicas or read models.
- **Domain event:** notification that a business event occurred, such as `OrderPlaced` or `StockReserved`.
- **Data owner / source of truth:** the component authorized to decide and update authoritative state.
- **Derived data / projection:** data copied, aggregated, or computed from the source to serve read needs.

An entity can appear in multiple flows while still having a single **authoritative data owner**. For instance, an order line can store the product name at purchase time; that name is a historical snapshot owned by Order, meaning Order does not get to arbitrarily modify Catalog's master product name.

### 2.2. Transactions and Consistency

**Local transaction:** a set of changes within one storage engine backed by appropriate ACID mechanisms, committing or rolling back atomically inside that database.

**Business invariant:** a condition that must hold under business policy—for example, "do not confirm bookings beyond capacity", "one payment request key must never produce two charges", or "ledger debits and credits must balance".

**Strong/immediate consistency:** once an operation finishes, mandatory conditions are already enforced; typically requires local transactions or verifiable synchronization.

**Eventual consistency:** states across components may temporarily diverge before converging once events/syncs finish processing. Never apply it to invariants requiring immediate enforcement unless an equivalent business protocol protects them.

**Business transaction / process:** a multi-step business activity potentially spanning local transactions, external calls, user waits, or asynchronous messages. One business transaction does not automatically map to one ACID transaction.

### 2.3. Service Cut Point

A cut point is a responsibility boundary with explicit communication contracts, an independent data lifecycle, and relatively autonomous evolution and operation. A strong cut point exhibits **high internal cohesion**, **low external coupling**, and avoids cross-boundary synchronous transactions for most use cases.

Do not equate cut points with controller layers, database tables, endpoints, small jobs, or individual teams/developers. Those provide signals, yet final decisions must rest on the business model and real dependencies.

## 3. Gathering Inputs Before Diagramming

Select high-impact use cases: revenue paths, write-heavy flows, incident-prone journeys, latency-sensitive operations, and cross-team workflows. For each use case, capture:

| Item | Questions to answer |
| --- | --- |
| Actor and entry point | Who triggers it? API, UI, batch, cron, or event? |
| Business command | What end state does the user want? Which action has write authority? |
| Processing steps | In what order do steps run? Which can run in parallel or asynchronously? |
| Entities / aggregates | Which entities does each step read, write, lock, or recompute? |
| Data stores | Which tables, databases, caches, object stores, search indexes, and external systems are involved? |
| Conditions to uphold | Which invariants must hold immediately? Which only need eventual convergence? |
| Current transaction | Which SQL statements or mutations currently share one transaction? |
| Latency and load | What are p95/p99 latency, throughput, payload sizes, network hops, and wait times? |
| Failure path | If step three fails after two steps succeeded, what does the system do? |
| Ownership and change | Who is accountable? Which use cases routinely touch the same code/tables? |

**Model only high-value flows**, ensuring each includes both the success path and at least one realistic failure path. Studying only happy paths makes a cut point look clean even when reality requires messy rollbacks.

## 4. Mapping Data Flows by Read/Write Responsibility

Start with a simple diagram from request to data:

```mermaid
flowchart LR
    Client["User / API client"] --> App["Current application"]
    App --> Catalog["Read product"]
    App --> Order["Create order"]
    App --> Stock["Check and reserve stock"]
    App --> Pay["Request payment"]
    Catalog --> ProductDB[("Product data")]
    Order --> OrderDB[("Order data")]
    Stock --> InventoryDB[("Inventory data")]
    Pay --> Gateway["External payment gateway"]
```

This diagram shows **activities**, not proof that every box is a microservice. To evaluate cut points, annotate:

1. **Mark data owners:** Catalog owns product info; Inventory owns available quantities and reservations; Order owns order lifecycle; Payment owns payment transaction state.
2. **Mark every write arrow:** which component has permission to mutate records or enforce invariants? Do two modules ever `UPDATE` the same table?
3. **Mark derived data:** names, prices, and taxes at order time may live as snapshots inside Order; summary reports may draw from projections.
4. **Mark cross-domain joins:** which queries currently join Catalog tables with Order or Payment? Once split, must they switch to query APIs, read models, or snapshots?
5. **Mark synchronous dependencies:** how many systems must a single request wait on? Are there sequential call chains or dependency cycles?

Distinguish **reference data** from **write authority**. One service may hold a read-only copy of another service's data, yet all authoritative writes must flow through the owner or an owner-published protocol. When two services freely update the same table, the boundary cannot operate independently.

### 4.1. Data Ownership When Multiple Places Use the Same Data

Suppose a buyer updates their default address in Customer. Historical orders must preserve the shipping address locked at checkout, so Order owns `deliveryAddressSnapshot` for that order. Updating a Customer address must never silently alter already-confirmed orders.

These two pieces of data carry different business semantics. Assigning ownership by business semantics prevents sharing tables merely because column names match.

### 4.2. Read Models and CQRS Are Options, Not Mandates

For an "Order History" screen, clients may need product names, totals, payment status, and shipping status. Calling five services synchronously on every page load degrades latency and end-to-end availability.

You can maintain a read model updated via domain events, shaped specifically for querying. When introducing projections, specify acceptable lag, update ordering, rebuild strategy, and how stale states appear in the UI. You do not have to apply CQRS everywhere just because you use microservices.

## 5. Mapping Transaction Flows and Setting Commit Boundaries

After the data diagram, tabulate the step-by-step sequence **for each use case**, noting local transactions, service calls, side effects, and potential failures.

Example ordering workflow:

| Step | Action | Expected owner | Transactional nature | On failure |
| --- | --- | --- | --- | --- |
| 1 | Validate request, check deduplication key | Order | Local transaction or idempotency record | Reject or return prior result |
| 2 | Create Pending order and write event to outbox | Order | Single local transaction | Roll back both order and outbox row |
| 3 | Reserve stock | Inventory | Local transaction on stock data | Emit `StockReservationRejected` |
| 4 | Request payment authorization | Payment + gateway | External call outside DB; persist outcome separately | Bounded retry / report failure |
| 5 | Confirm order | Order | Local transaction advancing state | Retry message handling, reconcile |
| 6 | Prepare fulfillment | Fulfillment | Separate process, potentially async | Create remediation / compensating task |

**You cannot wrap all these steps inside one ACID transaction** across payment gateways and independent systems. Holding SQL database locks open while calling external APIs is also hazardous: locks are held too long, connections time out, and provider-side effects cannot be rolled back by SQL.

Define **commit points** explicitly. For instance, persisting a `Pending` order and outbox row commits together; reservation and payment proceed subsequently with explicit states. `Pending` is a valid business state, not a temporary glitch to sweep under the rug.

### 5.1. Illustrative Sequence Diagram

The diagram below shows **one design option**, not a universal blueprint for every commerce system:

```mermaid
sequenceDiagram
    participant U as Buyer
    participant O as Order
    participant I as Inventory
    participant P as Payment
    participant G as Payment gateway
    U->>O: PlaceOrder(requestId)
    O->>O: ACID: Order Pending + outbox
    O-->>U: Pending + orderId
    O-->>I: OrderPlaced (event)
    I->>I: ACID: create reservation + outbox
    I-->>O: StockReserved (event)
    O-->>P: PaymentRequested (event)
    P->>P: Record payment attempt/idempotency
    P->>G: Authorize(paymentKey)
    G-->>P: Authorized
    P-->>O: PaymentAuthorized (event)
    O->>O: ACID: Pending -> Confirmed
    U->>O: GET /orders/{id}
    O-->>U: Confirmed
```

If Inventory cannot reserve enough stock, Order can move to `Rejected` without calling Payment. If Payment fails after stock was held, the workflow must trigger reservation release and close the order per policy. If Payment authorized funds while Order updates slowly, the system relies on retries/idempotency or reconciliation rather than charging again.

Choosing whether to reserve stock before or after payment depends on industry norms, reservation policies, financial constraints, and reversibility. For actions that cannot be compensated, reshape the model to uphold the invariant inside one boundary rather than forcing a brittle saga.

## 6. Using Invariants to Decide Whether to Cut

A decisive question: **"Which data must participate in a single atomic decision?"** When multiple tables must commit together to uphold a mandatory invariant, that is strong evidence to keep them inside the same aggregate or service boundary.

Examples:

| Invariant | Where to enforce | Implication for cut point |
| --- | --- | --- |
| Available stock must not go negative on hold | Inventory, at reservation decision point | Stock writes and reservations must coordinate consistently under one owner; never let other services decrement stock directly |
| Balanced accounting journal entries | Ledger / Accounting | Debits/credits belong in the same appropriate transaction; splitting per entry breaks the invariant |
| Unique order code and valid state transitions | Order | Order record and core transitions share one owner |
| One payment request cannot execute twice | Payment with gateway idempotency | Do not solve by letting Order retry arbitrary charge requests |
| Shipping address on confirmed order stays fixed | Order | Persist snapshot instead of reading Customer live on every view |
| Dashboard reflects revenue after a few seconds | Reporting projection | Tolerates eventual consistency; separate read path |

### 6.1. Challenging "Must Happen Simultaneously" Rules

Whenever a designer asserts "these two datasets must update at the exact same instant", ask:

1. Is this a **genuine legal/business constraint** or merely an artifact of the current database schema?
2. Can users reasonably observe an intermediate **Processing/Pending** state?
3. If one step fails, is there an unambiguous corrective action?
4. If states diverge briefly for seconds or minutes, what is the actual consequence?
5. If networks drop or messages arrive twice, where is the invariant still protected?

If strict atomicity is mandatory and no equivalent protocol is viable, **do not cut across that boundary**. When the business permits waiting and compensating, a workflow of local transactions may fit well.

### 6.2. Aggregates First, Microservices Second

In DDD, aggregates typically protect local invariants via transactions. A bounded context can house many aggregates. One microservice can realize a bounded context or a logical slice of it, depending on team capacity and deployment needs.

Never equate "one aggregate = one microservice" or "one table = one microservice". Overly tiny services force multiple API calls per business command, inflating coupling and transactional complexity.

## 7. Analyzing Cross-Boundary Dependencies

### 7.1. Data Dependencies

- **Shared write:** two modules update the same table or share write access to one aggregate. Signals an unclear cut point.
- **Shared read:** multiple modules read a dataset; solvable via APIs, caches, snapshots, projections, or data products.
- **Cross-database join:** if read use cases continually join multiple domains, weigh read models or deferring the split depending on freshness needs.
- **Lockstep schema changes:** if altering one field forces multiple components to deploy together, contracts or ownership are weak.

### 7.2. Transactional Dependencies

- **Atomic write:** mutations that must commit together to uphold hard invariants; keep close together.
- **Long business process:** spans multiple steps with intermediate states; suitable for sagas/process managers.
- **External side effects:** payments, emails, carrier dispatches cannot roll back via SQL; design dedicated handling.
- **Tight synchronous chains:** if one request blocks on A → B → C → D, each with distinct timeouts/errors, tail latency and failure amplification grow.

### 7.3. Change and Organizational Dependencies

- Two code areas consistently edited together for single tickets point to cohesion or misplaced boundaries.
- Team A asking Team B for permission to alter Team B's table signals muddy ownership.
- Teams with distinct scaling/deployment cadences can benefit from independent services **if** data and transactions permit.

Evaluate all dependency types together. A cut point that looks tidy on a domain sketch yet incurs 12 synchronous calls and splits a core transaction probably should not be separated.

## 8. Evaluating Edges on the Dependency Graph

Represent each group of business responsibilities as a node. Connect two nodes whenever there is a write, transaction, synchronous read, event, or co-change dependency. For each edge, note:

| Edge attribute | Evaluation question |
| --- | --- |
| Interaction frequency | How many calls per request or per second? |
| Synchronicity | Must the caller wait immediately or can it receive results later? |
| Consistency constraint | Is there a hard invariant requiring simultaneous truth? |
| Data sharing | Are there shared writes, foreign keys, or cross-domain business joins? |
| Criticality | If the edge fails, which capabilities stall and at what cost? |
| Co-change rate | Are both sides frequently edited and deployed together? |
| Substitutability | Can snapshots, caches, events, contracts, or read models replace direct coupling? |
| Split cost | How much latency, tooling, staffing, data duplication, and ops overhead does splitting add? |

A practical workshop aid is scoring the pressure to **stay in the same boundary** from 0 to 3 across criteria:

- 0: minimal dependency or clean asynchronous interaction.
- 1: clear contract dependency, low cost to separate.
- 2: frequent synchronous calls, shared data, or regular co-changes.
- 3: hard atomic invariant, tight shared writes, or high-risk coupling.

You can sum team-defined weighted scores to **prioritize investigation**, though scoring is not an automated architecture algorithm. A single edge scoring 3 on an invariant can justify keeping two responsibilities under one owner even when other scores are low. Tune weights and thresholds to your context rather than applying them mechanically.

### 8.1. Rules for Reading the Graph

- Nodes linked densely, changing together, and sharing transactions usually belong **inside one boundary for now**.
- Edges consisting mostly of domain events with low real-time read needs and crisp ownership are **candidate cut points**.
- Nodes serving heavy read traffic while changing rarely may warrant **extracting read models or workers** before splitting the whole domain.
- Critical cross-service edges must specify timeouts, retry strategies, contracts, and failure handling.
- Dependency cycles A → B → C → A signal a need to redesign use cases or rebalance responsibilities.

## 9. Choosing Communication Models Once Cut Points Are Identified

### 9.1. Synchronous Request/Response

Suited when callers need immediate answers, such as lookups informing an interactive screen decision. Define latency budgets, timeouts, and error contracts.

Risks: deep synchronous chains tie end-to-end availability to every link; uncontrolled retries amplify load or duplicate effects.

Never route across three services just to verify an invariant owned by one party. Move the decision to the owner and expose a business-level command.

### 9.2. Asynchronous Domain Events

Suited when announcing facts that occurred so other components can react later. For example, `OrderConfirmed` can trigger invoicing, notifications, and analytics.

Design explicitly:

- Past-tense names reflecting **committed facts**, not vague requests.
- Include `eventId`, `aggregateId`, schema version, and correlation metadata.
- Consumers tolerate duplicates idempotently.
- Ordering may vary across partitions; where per-aggregate ordering matters, use partitioning, sequence numbers, or version checks.
- Messages can be delayed or lost during failures without durable publishing.
- Provide replay, dead-letter handling, lag monitoring, and poison-message procedures.

### 9.3. Saga / Process Manager

When a business process spans multiple services, each restricted to local transactions, a saga coordinates steps and compensating actions where needed.

- **Orchestration:** a process manager persists state and decides the next step; easier to observe for complex workflows.
- **Choreography:** participants react to events; simple for short flows, harder to follow as implicit dependencies grow.
- **Compensation:** a **new business action**, not a perfect undo. Refunds, reservation releases, and shipment cancellations carry fees and rules; some actions cannot be reversed.
- **Reconciliation:** scheduled or event-driven checks detecting stuck states; essential for payments and external integrations.

Never use sagas to "work around" an unnatural data split. If a workflow demands excessive compensating steps, revisit responsibility grouping or business rules.

## 10. Ensuring Local Transactions and Reliable Messaging

### 10.1. Transactional Outbox

Common bug: `Order` commits to the database, then the process crashes before publishing `OrderPlaced`. The order exists, yet other services never hear about it.

Transactional outbox closes this gap:

1. Within the **same local transaction**, persist both the business change and an outbox record.
2. Commit the transaction.
3. A worker/relay reads the outbox and sends events to the broker.
4. Mark the outbox row sent only after broker acknowledgment per configured guarantees.

The relay may redeliver on retries or crashes, so consumers must still handle **at-least-once** delivery idempotently. Outbox alone does not guarantee "exactly-once" across every system.

### 10.2. Idempotency and Deduplication

For commands with side effects, attach a unique request key scoped appropriately; on duplicates, return the original outcome or skip re-executing side effects. For example, Payment passes a stable `idempotencyKey` to the gateway and persists its own transaction record.

Avoid "on error, immediately retry charging with a fresh key": that easily produces double charges. When a gateway response is indeterminate (timeout after sending), query or reconcile status using the original key.

### 10.3. Isolation, Concurrency, and Contended Data

Splitting services does not eliminate race conditions inside an owner. Inventory must prevent two requests from claiming the last item using conditional updates, optimistic concurrency, locking, or suitable database controls. The check `available >= requested` must execute atomically at the decision point.

Never treat a fast read cache as sole authority for stock availability when exact inventory is a hard invariant. Caches help display estimates, while the owner decides at reservation commit time.

## 11. Analyzing Failure Paths and Intermediate States

For every cross-boundary step, document:

- **Timeout:** could the receiver have succeeded even though the caller timed out?
- **Duplicate:** if a command or event arrives twice, will data be written twice?
- **Out of order:** a newer message arrives before an older one; how do versions/state machines arbitrate?
- **Partial failure:** some steps succeed while another fails; which business states remain valid?
- **Poison message:** where does a chronically failing event go, and who gets alerted?
- **Stale read:** clients observe slightly outdated state; does UI explain "processing" or guarantee read-after-write when needed?
- **Extended outage:** can workflows recover, reconcile, and resume once systems come back?

Example order state machine:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> AwaitingPayment: Stock reserved
    Pending --> Rejected: Out of stock
    AwaitingPayment --> Confirmed: Payment approved
    AwaitingPayment --> Cancelled: Payment failed or expired
    Confirmed --> Fulfillment: Shipping initiated
    Fulfillment --> Completed: Delivered successfully
    Fulfillment --> Exception: Error requiring handling
```

States and transitions must be governed by the **Order owner**. Payment and Inventory supply domain outcomes; they must not arbitrarily `UPDATE` order status inside a shared database.

For steps that cannot immediately undo, define explicit policies for `Exception` states, manual interventions, SLAs, and customer support procedures. Missing failure paths indicate a flow is not ready to split.

## 12. Example Decomposition of an E-Commerce System

Suppose an existing system already contains Catalog, Inventory, Order, Payment, Fulfillment, and Notification modules sharing one application and database. The team wants faster Catalog releases and independent scaling for image processing. Flow analysis yields a hypothetical assessment:

| Proposed boundary | Owned data | Key invariants / transactions | Cross-boundary dependencies | Notes |
| --- | --- | --- | --- | --- |
| Catalog | Products, categories, descriptions, media metadata | Products have valid statuses and attributes | Order keeps purchase-time snapshots; Search uses projection | Candidate to extract if release/scale differ |
| Inventory | Stock balances, reservations | Never accept reservations past sellable stock policy | Receives reserve requests; emits outcomes to Order | Needs clear write owner; avoid shared `UPDATE stock` |
| Order | Orders, order lines, lifecycle states | Valid state transitions, locked totals/snapshots | Consumes stock, payment, and shipping outcomes | Central order state machine |
| Payment | Payment attempts, authorizations, refunds | Prevent double capture, track transaction state | External gateway, notifies Order | Justified split for security/integrations if team is ready |
| Fulfillment | Shipments, pick-pack-ship workflow | Never ship ineligible orders, manage fulfillment state | Consumes `OrderConfirmed`, emits shipment status | Extractable when logistics operations evolve independently |
| Notification | Templates and delivery history | Prevent duplicate sends beyond policy | Consumes events across domains | Async nature fits worker/service extraction |

For instance, a query linking `order_line` to product name can be satisfied by a **product-name snapshot at order time**, keeping Order history accurate even after Catalog renames items. An aggregated delivery dashboard can use projections fed by Fulfillment and Order; if a few seconds of lag is acceptable, avoid synchronous joins on every page load.

Conversely, if business rules mandate that credit-limit checks, invoicing, and ledger postings obey an unbreakable financial invariant simultaneously, do not split them into separate services just because tables carry different names. Analyze invariant ownership and commit protocols first.

### 12.1. Evaluating Two Competing Cut Points

**Option A — Split `Order` and `OrderLine` into two services**

Every create/edit/cancel operation would synchronize across two services; totals and line items jointly form Order invariants. This inflates calls, partial-failure risks, and pointless distributed transactions. Normally, **keep `Order` and `OrderLine` inside one boundary**.

**Option B — Split `Catalog/Search` from `Order`**

Catalog updates descriptions, images, and taxonomy at its own pace; Order saves checkout-time snapshots. Search indexes asynchronously. If checkout requires no shared transaction with Catalog, this is a **far more sensible split candidate**. You still must handle valid prices, promotions, sales cutoffs, and discontinued products at confirmation time.

These examples illustrate reasoning; real boundaries depend on your specific invariants and policies.

## 13. Decision Table: Keep Together, Split, or Reshape Flow

| Signal | Preferred action |
| --- | --- |
| Two parts guard one invariant requiring atomic commit | Keep under same owner/aggregate or redesign business rules before splitting |
| Two parts share only read data and tolerate lag | Identify source of truth; consider projections, snapshots, or APIs |
| One part is mainly resource-heavy batch/worker jobs | Extract workload/worker independently, even if business core stays a modular monolith |
| Two domains have independent roadmaps/releases and minimal cross-writes | Candidate service boundary |
| Changes routinely touch multiple services and force joint releases | Re-examine cut points, contracts, and coupling |
| Long transactions with compensatable steps | Consider saga/process manager and intermediate states |
| Transactions involve external side effects not rollbackable by SQL | Use idempotency, reconciliation, and stateful workflows; avoid holding DB locks across network calls |
| One API chains sequentially across too many services | Move decisions to the right owner, consolidate use cases, or add read models |
| Missing observability, ownership, and stable CI/CD | Strengthen platform and module boundaries before extracting more services |

Choosing **not to split yet** is a valid outcome. Proving a module should stay inside a modular monolith is a valuable analytical result.

## 14. Workshop Process from Data to Cut Points

### Step 1. Pick Representative Flows

Choose 3–5 write-heavy, multi-step, or frequently changed use cases, including at least one failure or reversal case. Attach business priorities and latency/reliability targets.

### Step 2. Build the Data Map

Chart commands, queries, events, tables/databases, and third parties. For every write, document exact owner, current transaction, calling code, and readers. Flag shared writes and cross-joins.

### Step 3. Mark Invariants and Commits

Flag where "a business decision becomes truth": order confirmed, stock held, payment authorized. Group mutations requiring atomicity. Separate immediate invariants from asynchronously updated projections.

### Step 4. Simulate Failures

For every cross-boundary edge, test timeouts post-commit, duplicate retries, lost events, reordered messages, ambiguous gateway replies, and partial failures. Draw state machines with compensating/reconciliation actions.

### Step 5. Propose Boundaries

Group activities protecting shared invariants, changing together, and sharing transactions. Mark communication lines via API or event contracts. Each boundary must have an unambiguous data owner and accountable team.

### Step 6. Compare Costs and Benefits

Weigh options: refine modules in place, extract a worker, split one bounded context, or decompose further. Estimate network calls, cross-domain transactions, latency, operational footprint, and independent deployability.

### Step 7. Pilot One Slice

Select a flow with clear ownership and invariants. Establish contracts, tracing, idempotency, and logging first; roll out incrementally via strangler pattern if appropriate. Observe production-like metrics while keeping rollback or traffic-shift paths ready.

### Step 8. Re-Measure Post-Deployment

Compare before/after on comparable workloads: change lead time, coordinated change count, p95/p99 latency, error rate, recovery time, event lag, stuck transactions, and infrastructure cost. If distributed overhead outweighs gains, adjust boundaries and halt further splitting.

## 15. Cut Point Analysis Worksheet

Include this template in design documents:

| Field | What to record |
| --- | --- |
| Use case | Command name and desired business outcome |
| Actor / trigger | User/API/event/batch |
| Data read | Sources and freshness requirements |
| Data written | Aggregates, tables, expected owner |
| Mandatory invariants | Rules that must hold and when checked |
| Commit point | Step where local transaction commits |
| External side effects | Payments, emails, shipments, files, other integrations |
| Async opportunities | Steps allowing `Pending` state and eventual convergence |
| Failure/compensation | Retries, compensations, reconciliation, alerts, human owner |
| Cross-domain links | APIs/events, schemas, sync/async, latency budget |
| Cohesion | Co-changes, shared transactions, shared code |
| Recommendation | Keep / split / pilot; rationale and trade-offs |
| Validation metrics | Lead time, p99, error rate, event lag, cost |

### Brief Filled-In Example

- **Use case:** `PlaceOrder`.
- **Data written:** `Order` and `OrderLine` in Order's local transaction; reservation in Inventory's own transaction; payment attempt in Payment.
- **Hard invariants:** valid Order state transitions; reservations obey stock rules; payment requests never double-charge.
- **Consistency:** overall workflow state converges eventually; each domain enforces its own invariants.
- **Failure:** insufficient stock → `Rejected`; payment failure → release stock; ambiguous gateway reply → reconcile by `idempotencyKey`.
- **Cut-point verdict:** keep `Order` and `OrderLine` together; consider extracting Inventory and Payment once ownership, contracts, and operational readiness align.
- **Metrics:** orders stuck in `Pending`, time to `Confirmed`, duplicate-charge count, reservation errors, and cross-service changes.

## 16. Common Mistakes

**Slicing by table:** one service per table creates cross-network transactions for basic operations. Start from responsibilities, invariants, and co-change relationships.

**Slicing by UI screen:** a screen displaying cross-domain data does not justify creating a new service owning all that data. Use BFFs/read models while preserving ownership.

**Splitting first, fixing the shared database later:** multiple services writing to one database remain coupled on schemas, migrations, and locks; deployment independence is an illusion.

**Treating events as atomic transactions:** publishing events does not merge separate local transactions into an ACID unit. Account for duplicate delivery, reordering, mid-flow failures, and outbox/inbox patterns.

**Equating compensation with rollback:** issuing a refund is not the same as never charging; it carries fees, settlement delays, and reconciliation obligations. Pick cut points with real-world impact in mind.

**Neglecting the read path:** focusing solely on write commands forces UIs to fan out across many services on every read. Design read models/snapshots upfront.

**Leaving `Pending` states ambiguous:** in async flows, APIs and UIs must clearly express accepted-but-incomplete work rather than prematurely reporting "final success".

**Ignoring team boundaries:** even with clean transactions, blurred ownership and constant cross-team contract churn make service boundaries unsustainable.

## 17. Pre-Approval Checklist for a Cut Point

- [ ] Diagrams exist for commands, queries, events, and source data across key use cases.
- [ ] Every dataset has one authoritative write owner; shared writes are eliminated.
- [ ] Hard invariants, enforcement locations, and commit points are explicitly documented.
- [ ] No atomic transaction has been accidentally split into an uncontrolled call chain.
- [ ] Operations truly needing synchronous vs. asynchronous execution are identified.
- [ ] Plans exist for snapshots, projections, and cross-boundary read needs.
- [ ] Failure paths, duplicates, timeouts, message ordering, and partial failures have explicit business behavior.
- [ ] Idempotency, outbox, or equivalent reliability mechanisms exist where needed.
- [ ] Compensation and reconciliation workflows are viable for external side effects.
- [ ] Latency, deployment, tracing, testing, data, and on-call costs have been estimated.
- [ ] Alternatives such as a modular monolith or smaller extraction have been compared.
- [ ] Practical metrics are defined to verify gains after piloting.

## 18. Conclusion

**Data flows reveal who truly owns data; transaction flows reveal what must remain consistent together; change flows reveal which boundaries can operate independently.** When all three point toward the same boundary, the cut point rests on solid ground.

Keep responsibilities together when they protect atomic invariants or routinely change together. Extract only when ownership is clear, contracts are manageable, and distributed latency/cost is acceptable. For long-running business processes, design explicit state models, local transactions, and failure handling.

A thorough analysis may rightly conclude to **keep a modular monolith**, extract a single worker, or isolate just one bounded context. Value lies in decisions backed by real data and transactions, not in the number of microservices created.
