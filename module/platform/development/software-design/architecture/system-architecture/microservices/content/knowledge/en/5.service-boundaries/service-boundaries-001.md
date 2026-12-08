# Criteria for Internal Cohesion and External Coupling When Defining Microservice Boundaries

> **Topic:** Software Design Architecture → System Architecture → Microservices → Service Boundaries.
>
> **Learning Objectives:** identify internal cohesion and external coupling; use business, data, communication, change, and operational criteria to choose service boundaries; explain when to merge and when to split; validate choices using a realistic business flow.

## 1. Why Must Cohesion and Coupling Be Evaluated?

A system can be split into multiple services based on database table names, technical layers, development teams, or endpoint lists. Splitting this way is often very fast at the diagramming stage, but it can lead to chains of requests traversing many services, every change requiring updates across multiple repositories, and deployments requiring synchronization. In that case, we have multiple independently running processes but **have not yet achieved independent change**.

The two foundational criteria for designing boundaries are:

- **Cohesion — internal cohesion:** how closely the functions, data, rules, and responsibilities inside a service relate to **a clear business capability**.
- **Coupling — external coupling:** how much a service depends on other services to **execute, change, test, release, and recover**.

The typical goal is **high cohesion, with coupling controlled and sufficiently low**. However, this is not a mechanical formula: two operations that must guarantee a shared transactional invariant may belong within the same boundary, even if the business diagram shows two distinct concepts. Conversely, two functions that use the same framework do not belong in the same service because of that alone.

### 1.1. Practical Goals of Good Boundaries

A service with well-chosen boundaries can typically:

1. Explain its primary responsibility in a single business sentence, such as “manage the lifecycle of inventory reservations.”
2. Own the rules and data needed to make decisions within that scope.
3. Change a typical rule without forcing multiple other services to be modified and deployed simultaneously.
4. Expose an explicit contract to the outside and protect internal invariants.
5. Operate, be tested, and handle failures within its published scope of responsibility.
6. Have a specific owner accountable for quality, security, latency, and incidents.

This **does not require every service to be completely independent of all other services**. Payment, ordering, and delivery flows must coordinate. Boundary quality is shown in whether that coordination is **intentional, backed by stable contracts, and free from arbitrary responsibility spillover**.

## 2. Cohesion: What Is Good Internal Cohesion?

High cohesion is not simply “classes call each other frequently” or “classes all work with the same database.” It is the degree to which components serve a single business purpose and typically need to change together to preserve the rules of that purpose.

### 2.1. Cohesion by Business Capability

The first question: **what business outcome does the service produce?**

For example, in an e-commerce system:

- **Catalog** manages product display information, categorization, descriptions, and published attributes.
- **Inventory** manages sellable stock, reservations, stock receipts/issues, and reservation releases.
- **Order** manages order states and the change history of the ordering lifecycle.
- **Payment** manages payment requests, transactions with payment providers, and reconciliation.
- **Notification** handles policies for creating and sending notifications across channels.

The functions “create reservation,” “hold stock quota,” and “cancel reservation” have high cohesion within Inventory because together they protect sellable quantity. “Render HTML for email,” even though triggered after placing an order, is not necessarily Order's responsibility.

**Weak signs:** placing all controllers named Customer, Product, and Order into one service because they are all REST APIs; or placing all tasks for sending emails, calculating prices, updating stock, and recording payments into a single “Utility Service.”

### 2.2. Cohesion by Business Rules and Invariants

An **invariant** is a condition that must always hold true at the point the system commits a state; for example:

- Never confirm two reservations claiming the same unit of inventory if the total hold allowance is insufficient.
- Never apply the same refund request twice.
- Never transition an order from CANCELLED back to PAID due to a late-arriving event without following state-transition policies.
- Never allow an account to exceed the limit reserved in an authoritative transaction.

If multiple operations must be checked and committed **atomically** to protect the same invariant, that is a strong signal to keep them in the **same transactional boundary** or under a single decision-making owner. Splitting them solely because there are two different nouns can turn a local transaction into a complex distributed protocol.

Example:

~~~text
Inventory Service
  - reserveStock(sku, quantity, reservationId)
  - confirmReservation(reservationId)
  - releaseReservation(reservationId)
  - getAvailableToPromise(sku)
  - InventoryBalance
  - Reservation
  - Rule: do not confirm beyond the allowed reserved quantity
~~~

These components change together when stock-holding policies, reservation expiration times, or stock calculation rules change. Grouping by invariants is usually more reliable than splitting one service for the “inventory table” and another for the “reservation table” and forcing them to call each other for every update.

### 2.3. Cohesion by Reason to Change

A useful criterion is **“do these functions usually change together for the same business reason?”**

For example:

- Reservation expiration rules change → reserve, expire, and release operations must be reviewed together.
- Payment gateway provider changes → Payment's payment adapter, reconciliation, and callback handling change; Order's total amount structure does not necessarily change.
- Catalog image display changes → Inventory and Payment do not need to deploy.

If two sets of functions repeatedly change together because of *a single shared policy*, placing them in the same boundary can reduce coordination costs. If changes in one group are usually unrelated to the other yet force testing, releasing, or modifying each other's code, too many responsibilities may have been bundled together.

Be careful: **two files frequently appearing in the same pull request** does not prove they belong to the same service. That can be a consequence of team structure, frameworks, bulk migrations, or a coupling design that is already flawed. You must read the *reason for change*, not merely count files.

### 2.4. Cohesion of the Data Model

A service should manage a data model whose semantics and lifecycle are tied to its primary responsibility. Cases such as reservations and available quantities may need to be updated in a single local transaction.

However, two functions sharing a database does not prove high cohesion. Nor is every table a bounded context. Drawing boundaries by table leads to overly granular CRUD services: service A only holds Order, service B only holds OrderLine, service C only holds OrderStatus. Every order-creation operation must coordinate three places, increasing coupling and network failure overhead.

**Data ownership** must answer:

- Which service is permitted to create, modify, and delete authoritative data?
- Which service defines the meaning and invariants of that data?
- Through what contract do other services read the data?
- If a service goes down, who is still authorized to make decisions based on replicated data?

Sharing a database cluster at the infrastructure level is not necessarily wrong, but services must not arbitrarily access and directly modify each other's private tables; otherwise, autonomy exists only on the deployment diagram.

### 2.5. Cohesion by Lifecycle and Ownership

Two functions with the same ownership, release process, security, and operational requirements may benefit from residing in the same service. A team owning the entire reservation workflow typically handles incidents more smoothly than a model where responsibilities are scattered across multiple teams without a clear coordination protocol.

Even so, “same team” is **not the sole basis** for merging. Team structures can change; a service should have a business boundary durable enough not to require re-splitting every time the org chart changes.

## 3. Coupling: What Is External Dependency?

A single dependency is not yet a problem. The goal is to assess **the degree to which a change or failure in one service can force another service to change or stop serving**.

There are many different forms of coupling. A system may have low code-level dependencies yet still be tightly coupled at the data and operational levels.

### 3.1. Contract and Code Structure Coupling

Service A depends directly on the internal details of Service B when:

- A imports B's internal entities/domain models and infers B's rules on its own.
- A must be modified when B renames a database column or adds an attribute unrelated to the published API.
- A depends on internal classes or a shared library carrying all of B's domain objects.
- Every API change in B causes A to fail to build or run.

**Coupling is lower** when A only understands a stable contract: a business-intent command or a public event, with defined version/schema and error behavior.

Comparison:

~~~text
Depending on internal structure:
Order -> reads Inventory's stock_balance, stock_reservation tables
      -> calculates available = balance - reserved itself
      -> executes UPDATE reserved itself

Depending on published behavior:
Order -> Inventory.reserve(sku, quantity, reservationId)
      <- RESERVED | INSUFFICIENT_STOCK | UNKNOWN/PENDING
~~~

In the second approach, Inventory retains the right to change its storage model, reservation algorithm, and caching strategy, as long as contract semantics are preserved.

### 3.2. Temporal Coupling

Two services have **temporal coupling** when one requires the other to be up and respond immediately at processing time.

For example, a checkout endpoint calling sequentially:

~~~text
POST /checkout
   -> Customer Service
   -> Promotion Service
   -> Pricing Service
   -> Inventory Service
   -> Payment Service
   -> Shipping Service
   -> Notification Service
   -> return result
~~~

If every call is mandatory, a failure or latency spike in any dependency can cause the entire request to fail. The more dependencies on the critical path, the harder it becomes to guarantee end-to-end latency and availability.

Temporal coupling can be reduced by:

- Avoiding remote service calls for data that is already available and permitted to be replicated.
- Consolidating fine-grained operations into business-intent APIs to avoid chatty requests.
- Moving tasks that do not require an immediate response to events/queues: sending emails or updating analytics.
- Using caches/read models with explicit freshness policies.
- Separating **ACCEPTED/PENDING** states from **CONFIRMED/SUCCESS** when the business allows deferred processing.

**Asynchrony does not automatically eliminate coupling**: it shifts coupling from “must be up at the same time” to dependence on event contracts, delivery guarantees, message ordering, and eventual consistency.

### 3.3. Data Coupling

Often the most dangerous form of coupling occurs when multiple services depend on a detailed data model.

For example, Order directly queries the `PaymentTransaction` table to check whether payment has been made. When Payment changes its schema, its definition of “settled,” or how it stores multiple retry transactions → Order can break even if Payment's API did not change. If Order also updates Payment's table, neither can evolve independently and data accountability becomes unclear.

Solutions:

- One service is the **source of truth** for each decision.
- Other services use published APIs/queries/events; they only keep replicas serving their own needs.
- Event-updated read models must have rules for replay, recovery, reconciliation, and freshness.
- Do not use database integration or shared entity models as an implicit API.
- When a strong transaction across the same invariant is needed, reconsider the boundary instead of defaulting to a Saga for everything.

### 3.4. Version and Deployment Coupling

One sign that microservices are missing their goal is **coordinated deployment**: every change to Payment requires Order, Gateway, and Notification to deploy the exact matching versions within a tight window.

Causes may include backward-incompatible API changes, simultaneously upgraded shared dependencies, database migrations breaking old versions, or workflows with mixed ownership.

Ways to reduce this:

- Design **backward-compatible** contracts during rollout; add optional fields before removing old ones.
- Use **expand → migrate → contract** steps for schemas and events.
- Run consumer-driven contract tests at boundaries where appropriate.
- Maintain the ability to run old and new versions side by side during rolling or canary deployments.
- Include version/semantics metadata in events, with rules for handling unsupported messages.
- Avoid shared domain libraries that force multiple services to upgrade together just because one model changed.

“Independent deployment” does not mean arbitrary versions remain compatible forever; the organization needs a **published and tested compatibility window**.

### 3.5. Transaction and Consistency Coupling

A workflow spanning multiple services where every step must “all succeed or all roll back immediately” has very high **transactional coupling**.

For example, creating an order, reserving stock, confirming payment, and creating a shipment are tasks belonging to different owners. Requiring an atomic outcome across the entire system introduces distributed transactions or complex coordination, compensation, and reconciliation mechanisms.

Reduce coupling by distinguishing:

1. **Local invariants that must hold immediately:** handle within the same owner/transaction when possible.
2. **Cross-domain processes:** model as a state machine/Saga with observable steps and states.
3. **Deferrable side effects:** publish events or enqueue tasks after commit; consumers process idempotently.
4. **Uncertain failures:** represent UNKNOWN/PENDING states and query/reconcile rather than guessing from timeouts.
5. **Business-semantic compensation:** releasing a stock reservation or issuing a refund is not equivalent to a database transaction rollback.

### 3.6. Failure, Resource, and Operational Coupling

Two services may have independent source code yet depend on the same broker, database cluster, network gateway, or resource quota. A shared resource outage brings both down.

Other forms include:

- A retries infinitely when B is slow, further overloading B.
- A holds threads/connections while waiting for B, exhausting resources and dragging C down with it.
- A malformed schema/event from B causes consumer A to crash repeatedly or stall its queue.
- Two services share overly broad credentials and a common secret rotation schedule.
- A deployment changing a network policy or shared infrastructure breaks multiple services simultaneously.

Track the dependency graph, set timeouts/deadlines, limit retries, and apply bulkheads, circuit breakers, backpressure, rate limits, and graceful degradation policies. These mechanisms **do not fix flawed business boundaries**, but they reduce failure propagation from unavoidable dependencies.

### 3.7. Organizational and Coordination Coupling

A small change in Pricing requiring approvals, code edits, and deployments across four teams indicates organizational coupling. This may stem from unclear business boundaries or a “shared” service with no clear owner.

Conversely, one team managing too many unrelated domains can become a bottleneck even with low code dependencies. Boundaries should support teams **owning a value stream or business capability**, with autonomy to make changes within their scope and clear coordination contracts.

This relates to **Conway’s Law**: an organization's communication structure tends to be reflected in its system architecture. This is a signal to examine, not a reason to mechanically turn an org chart into a microservices diagram.

## 4. Reading Cohesion and Coupling Together

Both criteria must be examined on the same design. Maximizing cohesion alone while ignoring external coupling can produce overly tiny services; minimizing call counts by stuffing all business logic into one service can create an overly large service.

| Case | Internal Cohesion | External Coupling | How to Read the Signal |
| --- | --- | --- | --- |
| Inventory owns reserve, confirm, release, and stock invariants | High | Clear business contract with Order | Meaningful boundary |
| A service only handles CRUD for the OrderLine table | Low or overly narrow | Calls Order constantly, shares schema | Risk of “nano service” |
| A “Common” service containing email, tax, pricing, stock, accounts | Low | Many direct consumers | Likely a change bottleneck |
| Order directly modifies the Payment table | May look tidy in Order code | Very high data coupling | Ownership boundary violated |
| Notification consumes the OrderConfirmed event | High for notification responsibility | Event contract, queue, delivery semantics | Coordinated coupling |
| Order, Inventory, and Payment must deploy together every week | Even if services are small | Very high version/change coupling | Sign of a distributed monolith |

The key question is **“does this dependency exist because of a real business need or because of the current boundary split?”** A request needing payment confirmation from Payment is a natural business dependency. Order having to call ProductEntityService just to fetch a product name before creating an order line may signal overly fragmented objects or a missing read model.

## 5. Evaluating with Practical Signals

No single number proves a boundary is good. Combine **qualitative evidence from the domain** with **measured system data**.

### 5.1. Signs of High Cohesion

Check each service:

- Does it have a primary business mission that is easy to describe?
- Do its core commands jointly protect one or a few related invariants?
- Do its data share the same owner, semantics, and lifecycle?
- When a business policy changes, is most of the change contained within the service?
- Can the service test its core rules without spinning up most other services?
- Do its public APIs speak the same business domain language rather than being arbitrary table CRUD operations?
- Can you point out what clearly does not belong to the service's responsibility?

Avoid using “few classes,” “few lines of code,” or “few tables” as primary metrics. A service with many classes all serving one capability can have very high cohesion; a service with two classes and two unrelated responsibilities still has low cohesion.

### 5.2. Signs of High Coupling

Observe during changes and at runtime:

- A simple user story requires modifying multiple services simultaneously.
- Groups of versions frequently must be released together.
- Modifying a database column breaks tests in multiple other services.
- Long synchronous HTTP/gRPC chains or call cycles A → B → A exist.
- Each user request triggers many remote calls just to compute a single rule.
- A service must know another service's internal state machine or exception types.
- Component tests for service A can only run when standing up an environment close to production.
- Many shared libraries containing domain entities exist across services.
- Failure or overload of a non-critical service halts the critical path.
- Cross-team changes spend more time in meetings than in implementation.

A single signal alone is insufficient to conclude. For example, Payment may be mandatory and synchronous in one type of checkout; the question is **whether the system can separate non-synchronous tasks and handle situations when Payment does not respond**.

### 5.3. Dependency Matrix

You can build a matrix of services by interaction:

~~~text
                   Catalog   Pricing   Inventory   Payment   Notification
Order                 R          R         W          W           E
Catalog               -          -         -          -           -
Pricing               R          -         -          -           -
Inventory             -          -         -          -           -
Payment               -          -         -          -           E

Legend:
R = read/lookup via contract
W = request business operation
E = publish/consume event via contract
- = no direct dependency
~~~

Not every edge on the graph is “bad.” Add context:

- **Synchronous or asynchronous?** Is the endpoint on the critical path?
- **Ownership direction:** who owns the data, and who only consumes a copy?
- **Necessity:** can the edge be removed by changing the flow or using a local read model?
- **Stability:** do both sides frequently change together?
- **Failure propagation:** does B being slow stop A, or merely delay a background task?
- **Data state:** are there dependency cycles causing contention or long-lived transactions?

The matrix structure helps teams spot A ↔ B coupling cycles, “hubs” with too many consumers, and bottlenecks within a long request.

### 5.4. Change Data, Not Just Source Code Dependencies

If deployment history is available, sample recent business changes and record:

| Question | Good Sign | Sign Worth Investigating |
| --- | --- | --- |
| How many services are needed to complete a feature? | Most logic stays in the owner service, contracts stay stable | Multiple services modified for a single rule |
| Does a migration require simultaneous deployment? | Expand/contract, old and new versions run together | Downtime or simultaneous release required |
| How many flows are affected if a service fails? | Only truly dependent capabilities | Spreads to unrelated business capabilities |
| How many remote hops are on the critical path? | Hop count has a clear business reason | Many small, sequential, repetitive calls |
| Where does correctness depend? | Invariants have an owner/transaction boundary | Invariants span multiple services without a protocol |
| Do tests and releases require standing up the whole system? | Relatively independent component/contract tests | E2E is the only way to know a change is safe |

You can track the **change coupling ratio**: in a manually classified set of business changes, how many force edits to both service A and B. This is a pointer to ask “should we merge or revise the contract?”, not an absolute score: historical data is influenced by repository organization and how teams group pull requests.

### 5.5. Measuring Runtime Coupling

From distributed tracing and metrics, inspect:

- Number of remote calls per critical request.
- Depth of synchronous call chains.
- End-to-end and per-dependency p50/p95/p99 latency.
- Timeout/retry rates, circuit breaker open counts, queue depth/consumer lag.
- Percentage of failed requests by dependency; recovery time after a service outage.
- Number of cross-service incidents and time to identify the owner.

For example, if checkout p95 = 850 ms, where Order logic takes only 30 ms while waiting on four sequential calls accounts for most of the time, that is data to revisit API granularity, caching, parallelization, or synchronous boundaries. Never sum individual hop p95s directly to claim end-to-end p95; measure the actual distribution of the entire flow.

## 6. Combining with Domain-Driven Design

### 6.1. Business Capability and Bounded Context

In Domain-Driven Design (DDD), a **bounded context** is the boundary within which a model and business language have consistent meaning. It is a very useful tool for reasoning about service boundaries.

A word like “Customer” can carry different meanings:

- To CRM: contact details and customer care activities.
- To Billing: the legal entity responsible for payment.
- To Delivery: the delivery address and actual recipient.

Forcing three groups to use one giant Customer entity can cause coupling even though the object name is the same. It is better to assign owners and use a **published language / contract** to map related concepts.

**There is no mandatory rule that 1 bounded context = 1 microservice.** One bounded context may comprise multiple modules deployed together; initially, one service may contain multiple bounded contexts with clear code separation and internal ownership. Rely on deployment, scaling, team, and data consistency needs to decide operational units.

### 6.2. Finding Invariants and Transaction Boundaries Before Splitting

When mapping a business flow, mark:

1. Which state must always be immediately consistent?
2. Which write decisions require an atomic commit?
3. Who has sufficient information and authority to confirm?
4. Who is allowed to consume stale state or wait for events?
5. Which steps are retryable side effects?
6. If one step succeeds and a later step fails, what is the compensation or reconciliation rule?

From there, form an **aggregate** or transactional unit under a single owner. Different aggregates can reside in the same service if business cohesion is high and they must coordinate frequently, though this does not mean every change in the service must sit inside one giant transaction.

### 6.3. Context Mapping Diagram

Example:

~~~text
          +--------------------+
          | Catalog Context    |
          | Description & Pub. |
          +----------+---------+
                     |
            Published Product Snapshot
                     |
                     v
+--------------------+---------------------+
| Order Context                            |
| Order state, order line, customer intent  |
+---------------+--------------------------+
                |
       ReserveStock command
                |
                v
+-------------------------------+
| Inventory Context             |
| Quantity, Reservation, expiry |
+-------------------------------+

Order -> Payment: AuthorizePayment
Payment -> Order: PaymentAuthorized / PaymentFailed
Order -> Notification: OrderConfirmed event
~~~

Order needs a snapshot of product name/price at order creation time, but does not need to read Catalog's live tables every time an old order is displayed. Inventory owns reservation rights and does not let Order modify stock counts directly.

Every arrow is a relationship that must be explicitly specified: sync or async, failures, acceptable latency, contract versioning, idempotency, and data freshness.

## 7. Example Analyzing Three Boundary Options

Suppose a product has the following actions: create order, reserve inventory, calculate price, collect payment, and send confirmation.

### 7.1. Option A — Split by CRUD Entities

~~~text
OrderService       -> manages orders table
OrderLineService   -> manages order_lines table
StockService       -> manages stock
ReservationService -> manages reservations
PriceService       -> manages prices table
PaymentService     -> manages payment transactions
~~~

Every operation to add an order line must call multiple services. A change in ordering policy may require editing Order, OrderLine, Stock, and Reservation. Inventory invariants are split across Stock and Reservation; each service understands the internal data details of the others.

**Main problem:** services are too small relative to invariants and business capabilities. Even though each service has little code, business cohesion is not high and runtime, transactional, and change coupling are all large. This risks creating **nano services / a distributed monolith**.

### 7.2. Option B — Split by Business Capability

~~~text
Order
  - createOrder, changeOrderState, order history
  - Order + OrderLine in an appropriate aggregate

Inventory
  - reserve, confirm, release
  - Stock + Reservation sharing invariants

Pricing
  - quote calculation, promotion rules, and applicability conditions

Payment
  - authorize, capture, refund, reconcile

Notification
  - template/channel selection, sending and retrying notifications
~~~

Order sends a reserve command through an explicit contract, and Inventory decides how much can be held. Payment handles payment authorization requests separately. Notification consumes events after Order reaches a sufficiently certain outcome.

Advantages: each service has an explainable role, data and invariants have owners, and release cadence can be more independent. Remaining costs are Saga/state machine management, contract tests, tracing, and handling partial failures.

### 7.3. Option C — Keep Modules in a Modular Monolith

~~~text
Shared application
  - order module
  - inventory module
  - pricing module
  - payment integration module
  - notification module
~~~

Modules have explicit internal APIs, only owners can modify their data, and they share a deployment. This can be the right choice if the team is small, the system does not yet require separate scaling/deployment, or invariants are still evolving rapidly.

This option **does not mean the design lacks boundaries**. It can still maintain high cohesion and low inter-module coupling; shared deployment reduces network, security, tracing, and CI/CD overhead. Once evidence exists, the team can extract modules into services using the pre-defined contracts.

### 7.4. Which Criteria Decide the Option?

There is no conclusion that microservices are always better than a modular monolith. Choose based on the ability to achieve specific goals:

| Criterion | Entity CRUD Services | Business Capability Services | Modular Monolith with Boundaries |
| --- | --- | --- | --- |
| Business cohesion | Usually low / overly fragmented | Can be high if domain-aligned | Can be high at the module level |
| Local transactions | Fragmented | Within each owner; cross-domain coordinated explicitly | Usually easy if sharing a database |
| Network coupling | Very many hops | Hops with business meaning | Few or no internal hops |
| Independent deploy | Many deployments yet often coupled | Valuable when contracts are stable | Whole application deployed together |
| Operational cost | High relative to value delivered | Worth paying if scale/teams require it | Usually lower at small scale |
| Ease of later extraction | Hard if data coupling is high | Boundaries already designed for independence | Requires module discipline and data ownership |

## 8. Designing Contracts to Reduce Coupling Without Diluting Cohesion

### 8.1. Business-Intent APIs

Instead of letting external callers read/write storage models:

~~~text
POST /inventory-table/{sku}/increment-reserved
PATCH /reservation-row/{id}
GET  /warehouse-table/{id}
~~~

Publish meaningful commands:

~~~http
POST /inventory/reservations
Idempotency-Key: order-845-reserve-v1
Content-Type: application/json

{
  "orderId": "845",
  "sku": "BOOK-01",
  "quantity": 1
}
~~~

The response can describe the outcome:

~~~json
{
  "reservationId": "res-723",
  "state": "RESERVED",
  "expiresAt": "2027-01-11T10:00:00Z"
}
~~~

State codes must be published, such as `RESERVED`, `OUT_OF_STOCK`, `PENDING`, or `UNKNOWN`, along with timeout rules. Clients never directly update `reservedQuantity` in Inventory's database.

A good contract lets a service change its internal implementation while consumers keep using the exact same operation.

### 8.2. Reducing Coupling with Events

For example, Notification does not need Order to synchronously call “send email and wait for result” on the critical path. Order can publish an **OrderConfirmed** event after committing the order state.

~~~text
Order Service
  -> writes CONFIRMED and outbox event in the same local transaction
  -> dispatcher sends OrderConfirmed
  -> Notification Consumer
       -> selects template
       -> sends email
       -> records event as processed
~~~

Here Order only needs to know the semantics of a confirmed event, without knowing the email provider, template, or retry schedule. Notification owns those details.

However, events also create contracts: event name, fields, semantics, version, ordering, and duplicate delivery policy. Do not “reduce coupling” by publishing vague events like **EntityUpdated** and forcing every consumer to reconstruct all internal data to figure out what happened.

### 8.3. Do Not Arbitrarily Share Domain Models via Common Libraries

A shared package containing all JPA entities, internal enums, repositories, and business exceptions across multiple services can lock all versions together. Shared code can be useful for stable technical concerns (telemetry, authentication primitives, API contracts generated from schemas), but must avoid becoming an enterprise-wide object database.

If a consumer needs data from another service, use explicit DTO/event contracts and an **anti-corruption layer** to map into the consumer's internal language, rather than pulling the provider's entities in as its own.

### 8.4. Separating Commands and Queries as Needed

Sometimes Order needs to display item names, images, and snapshot prices without querying Catalog directly for every order line. You can store an immutable snapshot at order placement time or a read model updated via events.

Clarify that the snapshot is for **historical display**, not necessarily the valid price/stock for new orders. If a decision needs the current official price, an authoritative source must be used. Reading replicated data to reduce temporal coupling must be paired with a corresponding consistency/freshness policy.

## 9. Weighing Synchronous vs. Asynchronous Coupling

For each dependency, evaluate:

**Is an immediate result required?** If the user must know immediately whether payment was accepted, the API may need to wait on Payment with an explicit deadline. For sending emails or updating dashboards, waiting is usually unnecessary.

**Can a pending state be returned?** If the workflow is long, return ACCEPTED and track PENDING → CONFIRMED/FAILED. The API must define what “success” means so users are not misled.

**Can updates converge?** Events for prices, addresses, and permissions have different semantics; each type needs rules for event ordering, versioning, deduplication, and replay handling.

**If connectivity drops, who preserves the invariant?** Async does not solve the problem of two services needing to co-commit a strong invariant. Identify a single owner or use a coordination mechanism with a clear rationale.

**What is the debugging cost?** With async flows, trace IDs/correlation IDs, state machines, outbox/consumer lag monitoring, dead-letter queues, and reconciliation are real necessities. Do not move everything to events just to “make fewer REST calls.”

## 10. When Should Two Services Be Merged?

Two services A and B are merge candidates when multiple signals appear together:

1. They jointly enforce a transactional invariant without a clear ownership boundary.
2. Most business commands of A must call B immediately, and vice versa.
3. Policy changes consistently require modifying and deploying both A and B.
4. A and B co-own or directly access internal data tables.
5. Independent testing of A/B has little meaning because rules are split between the two places.
6. Both services have nearly identical scaling, security, and ownership needs.
7. Merging significantly reduces network/transaction failure costs without packing unrelated capabilities into the new service.

For example, “InventoryQuantityService” and “ReservationService” likely belong together in Inventory Service if every reservation must locally update stock counts under a shared invariant.

**Before merging**, verify the original reason for splitting: regulatory requirements, failure isolation, separate access permissions, or vastly different scaling profiles. If a real constraint exists, keep them separate and improve the contracts instead of merging completely.

## 11. When Should a Service Be Split?

A large service may warrant splitting when:

- It contains multiple weakly related business capabilities with distinct languages and change rules.
- Two teams need clear ownership and independent releases, yet constantly collide in the same codebase/release.
- One function has a vastly different load profile and needs independent scaling to control costs.
- There are clear security or operational isolation requirements.
- Data have independent owners and transactional boundaries, with no need for a shared strong transaction.
- Contracts between parts are stable enough to become APIs/events without fragmenting the critical path.
- Frequent changes in one part force the rest through unrelated testing and deployment.

For example, Catalog handles media administration and search interfaces. The system may consider splitting out Search Projection/Indexing when query traffic and the indexing model differ significantly from the core product management model. However, **Catalog still owns authoritative product description data**, while Search owns only the query projection/serving view, with an explicit synchronization and rebuild process.

**Do not split just because a class exceeds a line-count threshold, a file is too big, or the team wants “proper microservices.”** Refactor modules and interfaces first, measure real demand, and only then pay the distributed systems tax.

## 12. Step-by-Step Method for Defining Boundaries

### Step 1 — List Capabilities and Business Promises

Use the language of domain experts: “reserve stock,” “place order,” “process payment,” “issue invoice,” “deliver shipment”—do not start from “API Service,” “Database Service,” or “Common Utility.”

Specify concrete inputs, success outcomes, failure outcomes, and what callers are entitled to rely on after receiving a response.

### Step 2 — Map Business Changes

For several key scenarios, identify which rules a policy change will affect. Group rules with a single shared reason to change, while separating rules that only happen to sit behind the same endpoint.

For instance, “changing inventory hold duration from 15 to 20 minutes” should live primarily inside Inventory; it should not require editing Product and Payment.

### Step 3 — Identify Owners, Invariants, and Transactions

Map authoritative data, who decides state transitions, which operations must be atomic, and which data are read-only copies. If an invariant spans multiple proposed services, re-evaluate ownership placement.

### Step 4 — Draw the Dependency Graph per Use Case

Annotate command/query/event edges, synchronous/asynchronous calls, critical path vs. background work, failure modes, and retries/timeouts. Flag A ↔ B cycles and overly chatty endpoints.

### Step 5 — Consider Alternative Boundaries

Compare at least two options: keeping together in a module/service vs. splitting by bounded contexts or business capabilities. Choose based on deployment, load, ownership, data consistency, failure isolation, and cost requirements.

There is no need to maximize the number of services; for a small system, a good choice early on may be **just a modular monolith**.

### Step 6 — Trial a Vertical Slice

Implement a trial flow such as “place order and reserve stock.” Measure runtime dependencies, latency, failure handling, cross-service changes, contract testing, and deployment. Especially test cases where Payment succeeded but the response was lost, or events are redelivered.

### Step 7 — Specify Contracts and Ownership

Document concisely for each boundary: what the service is responsible for, what it is not responsible for, where authoritative data reside, which APIs/events are published, guaranteed error states and freshness, versioned schema evolution rules, and who supports incidents.

### Step 8 — Measure After Operating

Track changes requiring simultaneous deployment, release lead time, synchronous hop counts, p95/p99 retries/errors, cross-service incidents, operational costs, and accountability traceability. Boundaries are design hypotheses that must adapt as the domain, teams, and load evolve.

## 13. A Boundary Assessment Template

Use the following table during team design sessions. This is a **discussion framework**, not an automated scoring formula:

| Question Group | Needs Answering | Good Evidence |
| --- | --- | --- |
| Business purpose | Does the service have a primary capability and non-overlapping scope? | Description in business verbs, domain glossary |
| Invariants | What must hold true in a single commit? Who decides? | Aggregates, transactions, state machines |
| Data ownership | Who has write authority over the authoritative data source? | Schema/DB permissions, read/event contracts |
| Change cohesion | Which rules change for the same reason? | History of user stories and domain changes |
| Runtime coupling | Are multiple sync calls/hops needed at request time? | Traces, critical-path map, timeout budget |
| Change/release coupling | Does changing one service force upgrading another? | Release logs, contract tests, rollout plans |
| Failure coupling | Does one service dying break unrelated functionality? | Fault injection, timeouts, bulkheads, graceful degradation |
| Operational ownership | Who deploys, rolls back, takes on-call, and recovers data? | Team ownership, runbooks, SLOs |
| Benefits of splitting | Is independent scaling, security, or releasing needed? | Workload, SLAs, security requirements, delivery metrics |
| Cost of splitting | Must we add brokers, Sagas, tracing, tests, CI/CD? | TCO/effort estimates by workload and organization |

How to use: take a proposal like “split ReservationService from InventoryService,” answer each row, and discuss trade-offs. If you cannot point to an invariant that becomes safer, a team that gains autonomy, or a workload optimized by splitting, the proposal may be adding cost without clear value.

## 14. Common Mistakes

### Mistake 1 — One Data Table Equals One Service

CRUD services for Order, OrderLine, and OrderStatus typically must call each other for nearly every order creation. This creates high coupling and harder data consistency. Design by aggregates and business capabilities, not by table counts.

### Mistake 2 — The Smallest Service Is the Best Service

Microservice does not mean “as few classes as possible.” Too small increases latency, deployment overhead, tracing, and team coordination; too large loses independent change. Size only makes sense when combined with cohesion, coupling, and operational needs.

### Mistake 3 — Sharing a Database for Easy Integration

Sharing an infrastructure cluster can be acceptable in certain stages. Allowing Order to directly modify Payment or Inventory tables breaks data ownership, causing implicit migration and release coordination. Clear owners, API/event contracts, and access boundaries are better.

### Mistake 4 — Shared Domain Libraries to “Avoid Duplication”

Packing all business entities and enums into a common library can cause small schema changes to force version bumps across many services. Repeating a few DTOs/mappings in consumers can be less risky than sharing internal models; contract schemas are the integration point.

### Mistake 5 — All Communication Is Synchronous

A small request can become a long call chain. Keep synchronous calls only when the result is genuinely required for an immediate commitment; background work can be separated via events/queues with proper operational mechanisms.

### Mistake 6 — All Communication Is Asynchronous

Async introduces eventual consistency, duplicate/delayed events, state machines, and observability challenges. An invariant requiring a strong commit still needs an appropriate owner/protocol. “Event-driven” is a tool, not proof of good boundaries.

### Mistake 7 — Team Boundary = Service Boundary

Teams are one factor, but if a single business capability is split into multiple services just so each team owns a piece, teams may end up coordinating even more. Seek domain ownership and relatively stable interfaces.

### Mistake 8 — Looking Only at Compile-Time Coupling

Two services may not import any of each other's classes yet still query the same table, rely on a shared broker, require simultaneous deployment, or fail together when one times out. Runtime, data, operational, and release coupling must all be evaluated.

### Mistake 9 — Splitting the Whole System Before Understanding the Domain

While business rules are still unstable, multiple services may have to shift boundaries constantly. A modular monolith with clear module boundaries and internal events/contracts can be a low-risk step before extracting parts that truly need independence.

## 15. Hands-On Exercise: Designing Boundaries for a Ticketing Platform

Suppose a concert ticketing application has the following requirements:

- Display show details and seat maps.
- Temporarily lock seats for 5 minutes when a customer selects them.
- Process payments with a third-party gateway.
- Issue QR-coded tickets after payment is confirmed.
- Send emails containing tickets and track open rates.
- Aggregate hourly ticket sales statistics.

### Exercise 1 — Group by Cohesion

Propose bounded contexts/capabilities, such as Show Catalog, Seat Inventory/Reservation, Payment, Ticket Issuance, Notification, and Analytics. For each group, write one responsibility statement, authoritative data, and primary invariants.

Discussion hints: Seat and SeatReservation should share an owner to prevent double-selling a seat; whether an email was opened should not decide whether a ticket was issued; Ticket Issuance needs to know reliably whether payment was confirmed.

### Exercise 2 — Map Coupling on the Critical Path

~~~text
User selects seat
    -> SeatReservation.reserve()
    -> Payment.authorize()
    -> TicketIssuance.issue()
    -> Notification.send()
~~~

Determine which steps must have an immediate result, which can be PENDING, and which can run in the background. Do not forget the case where the payment gateway succeeds but the response is lost.

### Exercise 3 — Failure Analysis

Discuss three incidents:

1. Seat Reservation times out, though the seat may already have been locked.
2. Payment confirms success, but the event arrives at Ticket Issuance twice.
3. Notification goes down for two hours.

For each case, define the idempotency key, source of truth, retry/backoff, displayed state, and recovery behavior.

### Exercise 4 — Choosing to Split Services

If the team has only four developers and is testing market demand, compare a modular monolith with Seat/Payment/Ticket modules against deploying six microservices immediately. State what evidence would prompt you to split: surging seat-reservation load, constantly changing payment policies, distinct security requirements, or independent team ownership.

**Expected outcome:** a diagram with at least one clear owner per invariant, a list of essential dependencies, dependencies replaceable with events, and an explanation of why these boundaries reduce coupling while preserving cohesion.

## 16. Self-Check Questions

1. Why do two classes sharing a database not necessarily have high cohesion?
2. When is “changing together frequently” evidence to merge, and when is it just a symptom of existing coupling?
3. What is the difference between **data coupling**, **temporal coupling**, and **deployment coupling**? Give one example of each.
4. An API has a stable contract but always requires seven other services to be online to respond. What type of coupling remains?
5. Why should Order not directly modify the Reservation table even if doing so saves an HTTP call?
6. If Reservation and Stock must commit in the same transaction to prevent overselling, what boundary makes more sense than making each table a service?
7. Does event-driven architecture eliminate all coupling? What dependencies remain with event contracts and retry/deduplication?
8. Why can a shared library containing all domain entities hinder independent releases?
9. Must every bounded context always become a separately deployed microservice? Why?
10. If two services must deploy together for every change, where would you investigate the root cause before proposing a merge?
11. If a service is very large yet has high business cohesion and uniform scaling needs, must it be split just because of lines of code?
12. In the problem of selling a ticket for the last seat, analyze the cohesion among reserve, expire, and release operations; explain how to handle Payment timeouts.

## 17. Takeaways for Designing Service Boundaries

- **High cohesion** means a service focuses on one business capability and the rules/data needed to fulfill it; similar class names or a shared framework are not enough proof.
- **Low coupling** means changes, failures, and deployments in one service cause minimal unnecessary impact on other services; coupling has many dimensions: API, runtime, data, transaction, release, operations, and organization.
- Start with **business capabilities, bounded contexts, invariants, and data ownership**, then determine APIs, events, and deployment units.
- Keep operations requiring strong transactions within a single owner when appropriate. Cross-domain communication must have explicit contracts, idempotency, timeouts, handling for uncertain states, and reconciliation methods.
- A service can have many classes and still have high cohesion. A system with many small services can be tightly coupled, becoming a distributed monolith.
- Evaluate signals using **real changes and real traces**, rather than just counting services or drawing arrows.
- Split only when the benefits of independent change, scaling, security, or operations outweigh the costs of networking, data, testing, and coordination. Keeping a modular monolith is a valid choice when there is no reason to split yet.
- The final question to evaluate a boundary: **“Can a business change within this responsibility be understood, tested, released, and recovered primarily within this boundary itself?”**
