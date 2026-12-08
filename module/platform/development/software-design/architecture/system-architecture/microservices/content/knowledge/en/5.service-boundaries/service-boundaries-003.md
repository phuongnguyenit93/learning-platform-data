# Ownership of Behavior, Data, and Contracts Within Microservice Boundaries

## 1. Architectural Problem: Where Do Service Boundaries Actually Lie?

In a microservices architecture, a diagram containing boxes labeled Order Service, Payment Service, and Inventory Service does not prove that the system has separated responsibilities well. If Order still modifies payment tables, Payment still decides whether an order is confirmed, and every data field change forces services to deploy together, the drawn boundaries exist only at the process level.

A meaningful boundary must answer three interconnected questions:

1. **Who owns behavior?** Which service decides rules, invariants, and business outcomes?
2. **Who owns data?** Which service has authority to update the canonical state and interpret the meaning of that data?
3. **Who owns the contract?** Which service publishes the interface used to request behavior or observe information, while taking responsibility for the interface's semantics and compatibility?

These three ownerships turn a business capability map into units capable of independent change. They also provide the basis for resolving disputes when a feature requires data or rules from multiple capabilities.

**Learning objectives:** After this lesson, you can map ownership across a system, detect cross-boundary dependencies, design APIs/events with business semantics, separate read authority from write authority, assess the impact of contract changes, and choose how to handle a workflow spanning multiple services.

**Scope:** This lesson examines ownership **in software design**. “Data ownership” here refers to control over business state and access interfaces, and does not automatically equate to legal ownership, customer privacy rights, or administrative control over all physical infrastructure.

## 2. Mental Model: A Boundary Has Three Faces

Imagine each service as an accountable unit facing other services:

    Callers / external systems
                 |
                 | Command, Query, Event
                 v
        +-----------------------+
        | PUBLISHED CONTRACT    |
        | API / event schema    |
        +-----------+-----------+
                    |
        +-----------v-----------+
        | BUSINESS BEHAVIOR     |
        | Rules / invariants    |
        | Decisions / states    |
        +-----------+-----------+
                    |
        +-----------v-----------+
        | AUTHORITATIVELY       |
        | MANAGED SERVICE DATA  |
        | Aggregate / state     |
        +-----------------------+

A service does not necessarily own *all* the data it reads. It may receive information from other services and store replicas for querying or computing results. What matters is knowing **which values are authoritative**, **who is allowed to modify them**, and **which contracts allow others to act on or observe them**.

Examples:
- Inventory decides whether there is sufficient quantity to reserve and updates reserved quantities.
- Order decides order status based on received business outcomes.
- Payment decides the status of a payment transaction based on evidence and payment-system rules.
- Notification decides notification delivery status, but must not decide “payment succeeded” simply because an email was sent.

Each service needs a short, testable responsibility statement. If that sentence contains multiple verbs from unrelated domains, the boundary may be too broad. If a single rule must query five services before answering, the boundary may be split too finely or placed incorrectly.

### 2.1. A Bounded Context Is Not a Technology Name

In domain-driven design, a **bounded context** is the boundary within which a model and a set of terms have consistent meaning. The word “Customer” can mean different things in Billing, Marketing, and Support; there is no need to force all three to share a single entity or common Java class.

A bounded context is a candidate for a service boundary, but **it is not mandatory** that one bounded context equals one microservice or one repository. An organization can implement these boundaries as modules in a modular monolith first, then split processes when release or operational needs genuinely arise.

### 2.2. Ownership Must Come with Decision Authority

A service is considered an “owner” when it holds the authority to:
- Validate requests and allow or reject state transitions.
- Protect the invariants under its responsibility.
- Update the canonical state via transactions/write units under its control.
- Publish contracts and backward-compatibility policies for contract consumers.
- Observe, troubleshoot, reconcile incidents, and explain why the state reached its current value.

If other services can directly mutate data, bypass decisions, or interpret the owner's rules on their own, ownership is not yet enforced.

## 3. Behavior Ownership: Where Business Rules Are Decided

### 3.1. Behavior Differs from CRUD

“There is an `orders` table, so there is an Order Service” is a data-first way to draw boundaries. A better approach asks: **Which business decisions is Order responsible for making?**

For example, Order may be responsible for:
- Receiving order creation requests and validating them against ordering rules.
- Transitioning state from DRAFT to PENDING or from PENDING to CONFIRMED when conditions are met.
- Preventing unauthorized transitions, such as confirming a canceled order.
- Managing order confirmation deadlines and the actions required upon expiration.
- Publishing state-transition outcomes for other capabilities.

HTTP methods such as POST, PATCH, or DELETE are merely transport mechanisms. Contracts should express **intent**: `ConfirmOrder`, `CancelOrder`, or `ReserveInventory`, rather than granting every client arbitrary permission to edit a `status` field.

### 3.2. Invariants Live Where Authority to Protect Them Resides

An **invariant** is a condition that must hold true at critical decision points. For instance:

- One seat must not be reserved for two valid orders simultaneously.
- A refund must not exceed the refundable amount.
- A finally canceled order must not revert to processing merely because an old event arrives late.
- A charge request with the same idempotency key must not create two independent charges.

If Inventory owns available stock quantity, Inventory must check and enforce the no-overselling rule at reservation time. Order cannot read quantities from a cache and directly subtract from a stock column in a shared schema.

Example operation at the inventory source:

~~~sql
UPDATE inventory_stock
SET available = available - :quantity,
    reserved = reserved + :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity;
~~~

This illustrates **conditional writing and atomicity** inside Inventory. A real implementation must also validate positive quantities, check updated row counts, handle retries, verify active reservation expirations, and enforce relationships between total and reserved stock. If no row is updated, Inventory returns an out-of-stock or conflict result according to its contract.

The “no overselling” rule is protected **where data ownership resides**. A stale search result cannot replace this decision.

### 3.3. Who Owns Behavior When Multiple Capabilities Are Needed?

For example, “placing an order” involves:
1. Order receives the request and records the order in a processing state.
2. Inventory handles stock reservation.
3. Payment handles payment collection.
4. Order confirms or rejects the order based on the outcomes.
5. Notification sends notifications.

No service should arbitrarily execute internal work belonging to another service. A workflow orchestrator or state machine can **own the coordination process**, but must not claim authority to decide “payment succeeded” or “stock is available” on behalf of the specialized services.

Distinguish between:
- **Capability decision ownership:** Payment accepts, declines, refunds, and explains transaction status.
- **Cross-capability process ownership:** Order or a workflow component decides which step runs next, when to wait, how to compensate, and when the order is confirmed.
- **Presentation ownership:** A BFF/UI aggregates information and manages user experience, but is not where payment or inventory invariants are guaranteed.

A workflow can be coordinated via central commands (orchestration) or by parties reacting to events (choreography). Choose the mechanism based on complexity and observability; regardless of the choice, decision authority within each capability must remain clear.

### 3.4. Avoid Placing Business Rules in Clients or Gateways

An API gateway can authenticate identities, route traffic, apply rate limits, and enforce shared access policies. A BFF can shape data for the UI. However, if the gateway contains pricing algorithms, or the client concludes a refund is allowed based on stale data, rules become duplicated and hard to control.

Callers may perform early checks to improve UX; **the authoritative service must still revalidate** before executing the action.

## 4. Data Ownership: Who Decides Which Record Is Authoritative?

### 4.1. Data Ownership Means Write Authority and Interpretation

A practical model:
- Every important piece of business data has **one designated source of truth**.
- The owning service is the **only party authorized to perform valid writes** for that data through interfaces or internal jobs it controls.
- Other services can read via APIs, subscribe to events, or maintain **read replicas** under contract.
- Physical schema changes, constraints, semantics, and data lifecycle belong to the owner's responsibility.

This does not mean every service must have a dedicated database server. Two services can place separate schemas inside the same database cluster to reduce infrastructure costs, while still maintaining **isolated access permissions, migrations, and logical accountability**. If Order has permission to run `UPDATE` directly on Payment's table, separating instances later will not automatically restore the boundary.

### 4.2. A Table Can Have Many Readers, but Should Have One Write Authority

Example:
- Customer owns current contact profiles.
- Shipping needs the delivery address at the time of delivery.
- Billing needs the invoicing address for accounting records.
- Order needs the shipping address confirmed by the customer when placing the order.

Do not conclude that everyone may hold only one address record. There is a difference between a **current profile** and a **business snapshot**. Order can own a snapshot of the address taken at order creation because that is historical fact for the order, even if Customer later changes its address.

A model:

    Customer (current contact information)
         |
         | provides info / confirmation contract
         v
    Order (address snapshot locked for the order)
         |
         +--> Shipping (address used for delivery)
         +--> Billing  (address for accounting documents)

Having multiple copies does not violate ownership if:
- Each copy has a clear **purpose and effective timestamp**.
- Services do not use copies to arbitrarily alter another service's canonical state.
- Policies for updating or freezing snapshots align with business rules.

### 4.3. Data Ownership Does Not Forbid All Replicas

Valid replication cases:
- **Read model:** A service consumes `OrderConfirmed` events to build an order-history table for queries.
- **Cache:** Prices or product info stored temporarily with an explicit TTL.
- **Snapshot:** Orders store product names, unit prices, and addresses at checkout confirmation time.
- **Analytics:** Data warehouses fed from operational sources for reporting and analysis.
- **Search index:** Indexes rebuilt from product data and related attributes.

What must be specified is **consistency level** and lineage traceability:
- How stale can the replica be?
- Which data can drive decisions and which data are display-only?
- How are duplicate, late, missing, or out-of-order events handled?
- When conflicts occur, which source is trusted and how is reconciliation performed?
- When deletion or modification is requested, under what obligations are replicas updated?

### 4.4. Do Not Share Tables Just to Save an API Call

A common mistake:

    order-service  ----\
                        +---- shared_db.orders + payments + stock
    payment-service ----/
    inventory-service--/

This is **data sharing at the internal implementation level**. Column renames, index changes, constraints, or transactions in one service can break another. It also allows a service to bypass the owner's business policies.

A clearer boundary model:

    Order ---> Order DB / Order schema
      |
      +-- payment request --> Payment ---> Payment data
      |
      +-- reserve request --> Inventory --> Inventory data

Services may share physical database infrastructure, but must cross business boundaries only through published contracts. When consolidated reporting is needed, consider read models, query composition, or an analytical warehouse rather than directly joining internal tables of multiple services in an online business query.

### 4.5. Cross-Service References

Order needs to know `customerId` and `skuId`, yet does not need to own every Customer or Catalog detail. Instead of physical foreign keys across service databases, use **identifier references** alongside business validation mechanisms:
- At order creation, verify that product SKUs are sellable under published rules.
- Store required attributes as snapshots.
- Accept that reference information may change later.
- Design handling for cases where the source record is deactivated or no longer readable.

Do not use “no cross-service foreign keys” as an excuse to ignore correctness. Related invariants must still have proper verification mechanisms, such as confirmation at order placement or reservation workflows.

## 5. Contract Ownership: Who Publishes How to Interact?

A **contract** is the commitment callers can rely on when interacting with a service. It encompasses more than JSON shape:
- Business meaning of commands, outcomes, and statuses.
- Data fields, types, units of measurement, valid values, and semantics of missing/null values.
- Error codes and retryability.
- Authentication and authorization rules.
- Idempotency, ordering, latency, pagination, timeouts, and rate limits when committed.
- Versioning and compatible evolution paths.
- For events: when the event is considered to have occurred, publishing authority, how versions are read, and duplicate delivery or replay behavior.

An API returning HTTP 200 can still violate its contract if it returns “paid” when it has only queued the request with a payment provider.

### 5.1. Command Contracts Differ from Query Contracts

**Command:** Requests a service to *attempt to perform a behavior*.

~~~http
POST /inventory/reservations
Idempotency-Key: reserve-order-ord-123

{
  "orderId": "ord-123",
  "items": [
    { "sku": "SKU-7", "quantity": 2 }
  ]
}
~~~

Example success response:

~~~json
{
  "reservationId": "res-456",
  "status": "RESERVED",
  "expiresAt": "2026-11-12T10:00:00Z"
}
~~~

Meaning: Inventory applied business conditions and performed the reservation according to policy, not merely validated JSON syntax. The idempotency key prevents retried requests from creating unintended duplicate reservations, **within the retention and request-matching policy published by the API**.

**Query:** Requests to view known data, possibly via a read model.

~~~http
GET /orders/ord-123/summary
~~~

~~~json
{
  "orderId": "ord-123",
  "status": "CONFIRMED",
  "sourceVersion": 12,
  "projectionUpdatedAt": "2026-11-12T09:58:00Z"
}
~~~

If the summary is an asynchronous projection, the contract must specify potential lag. A Query returning stale data **does not grant callers permission** to directly edit canonical state to “make it match.”

### 5.2. Event Contracts Describe Facts That Have Happened

A domain event should express something that has already happened under the owning service's authority:

~~~json
{
  "eventId": "evt-9f1",
  "eventType": "InventoryReserved",
  "schemaVersion": 1,
  "aggregateId": "res-456",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-12T09:57:00Z",
  "data": {
    "orderId": "ord-123",
    "reservationId": "res-456"
  }
}
~~~

Inventory has the authority to publish `InventoryReserved` because it decides stock reservation. Order can consume the event to continue the workflow, but must not interpret it as “PaymentSucceeded.”

**Events differ from commands:** `InventoryReserved` states that reservation already occurred; `ReserveInventory` is a request for it to occur. Mixing the two meanings makes it unclear to consumers whether they may reject it or must execute an operation themselves.

An integration event does not need to expose the entire internal model. Fields should suffice for contract purposes, avoiding leakage of table details, unnecessary internal keys, or sensitive data.

### 5.3. What Does a Contract Owner Bear Responsibility For?

For APIs/events published by a service, the owning team:
- Writes documentation describing semantics rather than merely listing fields.
- Defines errors, intermediate states, and completion conditions.
- Maintains versions/compatible evolution paths for an agreed support window.
- Builds contract tests against known usage patterns.
- Publishes deprecation plans, timelines, and migration paths.
- Monitors contract errors, latency increases, and behavioral changes.
- Coordinates with contract consumers when breaking changes occur.

**Consumers also carry responsibilities:** Use fields according to published semantics, tolerate irrelevant fields if the format allows, declare critical expectations, and test their own flows. Contract ownership does not entitle the provider to make arbitrary unannounced changes.

## 6. The Three Ownerships Must Align

A design can be flawed even when each dimension looks reasonable in isolation.

| Scenario | Which Ownership Is Misaligned? | Consequence |
|---|---|---|
| Order sends `UPDATE` directly to Inventory's table | Data and behavior | Bypasses reservation rules; hard to change schema |
| Payment returns `rawGatewayStatus`; client infers completion | Contract and behavior | Every consumer interprets status differently |
| Two services expose `SetCustomerStatus` and write the same table | Behavior and data | No authoritative conflict resolution point |
| Inventory publishes `ProductPriceChanged` without managing pricing | Contract and business responsibility | Consumers trust the wrong source of truth |
| Catalog owns prices; Checkout saves locked unit prices | Can be valid if snapshots are distinguished | Each record has its own timestamp and meaning |
| BFF aggregates Order, Payment, and Inventory info for display | Can be valid if read-only | BFF must not decide invariants itself |
| Order orchestrates stock reservation and payment | Can be valid if Order only owns the workflow | Each service still validates its own commands |

A quick check question: **If this business rule changes, who must modify code? If data storage changes, who must deploy? If the contract format changes, who must be notified?** If the default answer is always “every service,” the boundaries have a problem.

## 7. End-to-End Example: Ordering, Payment, and Inventory

Suppose an e-commerce system consists of Catalog, Pricing, Order, Inventory, Payment, and Notification.

### 7.1. Responsibility Map

| Capability | Owned Behavior | Authoritative Data | Published Contracts |
|---|---|---|---|
| Catalog | Manage catalog info and product publication states | Product, category, current descriptions | `ProductPublished`, `GetProduct` |
| Pricing | Calculate prices and apply pricing policies on request | Price rules, price lists, versions | `QuotePrice`, `PriceChanged` |
| Order | Create, manage lifecycle, and confirm orders from business results | Order, order lines, order state, locked snapshots | `CreateOrder`, `CancelOrder`, `OrderConfirmed` |
| Inventory | Decide available stock and reserve/release items | Stock, reservations, movements | `ReserveStock`, `ReleaseReservation`, `InventoryReserved` |
| Payment | Collect funds, track transaction states, and issue refunds | PaymentAttempt, transactions, refunds | `ChargePayment`, `RefundPayment`, `PaymentSucceeded` |
| Notification | Send notifications; manage templates and delivery status | Messages, delivery attempts, templates | `SendNotification`, `MessageDelivered` |

The table above is just **one way to draw boundaries**. An organization may combine Catalog and Pricing if rules are tightly coupled and change at the same cadence. What matters is ensuring a single decision is not split across multiple parties with shared write rights.

### 7.2. Displayed Price vs. Order-Lock Price

A customer sees a price of 100,000 VND in the catalog. Pricing then updates the price to 95,000 VND. When creating an order, Order should not treat the “price displayed in the browser” as the final authority if policy requires price verification at checkout time.

A flow could be:

    Client -- CreateOrder(items) --> Order
                                     |
                                     +-- QuotePrice --> Pricing
                                     |     price + version + expiry
                                     |
                                     +-- ReserveStock --> Inventory
                                     |     reservationId
                                     |
                                     +-- Commit Order(snapshot price)
                                           |
                                           +-- Proceed Payment

Order stores a snapshot of the effective unit prices for an accepted order, while Pricing still owns current pricing policies. When Pricing changes tax, promotion, or price-list calculations, Order should not duplicate that entire algorithm into its codebase just to avoid an API call.

If the business allows time-limited price quotes, the `QuotePrice` contract must specify:
- Amount, currency, and whether taxes/fees are included.
- Expiration time or conditions under which the quote changes.
- Identifier/version for verification or recording on the order.
- Handling when a promo code is no longer valid.
- How multi-item orders maintain overall consistency.

### 7.3. Inventory Does Not Have Authority to Collect Money

After reserving stock, Order can request Payment to collect payment. Payment must enforce idempotency, track provider status, and handle timeouts where collection outcome is unknown.

If Payment returns `PENDING`, Order must not assume `FAILED` and immediately retry charging with a new key. It must monitor or reconcile according to the contract. `PaymentSucceeded` may be published only when Payment has sufficient evidence under its own policies.

When Payment fails, Order coordinates releasing inventory. However, Order does not directly update `inventory_reservation` to `RELEASED`. It sends the appropriate request to Inventory; Inventory executes the state transition and publishes the outcome.

### 7.4. Notification Does Not Control Order Status

A consumer receives `OrderConfirmed` to send a confirmation email. It can retry, render templates, and update delivery logs. If the email fails, depending on policy, the order can remain `CONFIRMED`. Email delivery failure is insufficient to automatically cancel a business-completed order.

This separation prevents email provider outages from cascading into order-placement failures.

## 8. Setting Boundaries by Rules and Change

There is no single algorithm for picking the right microservices. Proceed with these steps:

### Step 1 — Identify Capabilities and Business Language

Interview product managers and domain experts: what are the major events, consequential decisions, data, and success criteria? Record terminology per context. For example, “payment status” in Payment may have `AUTHORIZED`, `CAPTURED`, `REFUNDED`; in Order, it may only need `AWAITING_PAYMENT`, `PAID`, or `FAILED` in order-management terms.

Avoid forcing a company-wide status enum when contexts carry different meanings.

### Step 2 — Group Rules That Must Change Together

Examine change history and business scenarios. Rules that frequently change together, jointly protect an invariant, and share a domain language likely belong within the same boundary.

Hints:
- State-transition rules and aggregate data should stay close together.
- Features grouped solely on a UI screen do not necessarily belong in one service.
- Data co-located in an old database do not necessarily share a domain owner.
- One engineering team owning multiple capabilities does not mean they must all be merged into one service.

### Step 3 — Draw a Decision Authority Table

For each behavior, record:
- Who receives the command?
- Who has authority to approve/reject and why?
- Which invariants must always hold?
- Which canonical data must be read/written during the decision?
- Who emits the event confirming it occurred?
- Which services only observe or compose information?

If a row shows two services both acting as final decision makers, investigate why. They may be two distinct decisions sharing the same name, or the boundary may be poorly defined.

### Step 4 — List Cross-Boundary Dependencies

Distinguish:
- **Decision-time dependency:** Order must know whether Inventory can reserve stock.
- **Data dependency:** Reporting needs to aggregate Order and Payment.
- **Event dependency:** Notification needs to know when `OrderConfirmed` occurs.
- **Release dependency:** An Order schema change always forces Payment to deploy simultaneously.
- **Process dependency:** Two services must coordinate to complete a multi-step job.

Each type has a different solution: synchronous contracts, read models, events, phased compatible changes, or workflows/state machines. Do not resolve every dependency by chaining more synchronous APIs.

### Step 5 — Test with a Business Change

Pick an example: “Add a 15-minute stock-hold policy for unpaid orders.” Ask:
- Can only Inventory and Order's coordination logic be edited under the existing contract?
- Does Payment need schema changes for unrelated reasons?
- Does any service directly access Inventory's `expires_at` column and depend on internal storage?
- Can the change be tested and rolled out in phases while old consumer versions keep working?

Good boundaries keep relevant changes **focused where accountability lies**, with impact on the rest controlled through contracts.

## 9. Designing APIs to Preserve Behavior Ownership

### 9.1. Publish Intent, Do Not Open a Table-Editing Gate

An API like:

~~~http
PATCH /inventory/items/SKU-7
{ "available": 100 }
~~~

lets clients force a value that can bypass business rules. For tightly controlled inventory-admin tooling, such an API might make sense if server-side rules are enforced. For business consumers like Order, however, the following API is clearer in intent:

~~~http
POST /inventory/reservations
{
  "orderId": "ord-123",
  "sku": "SKU-7",
  "quantity": 2
}
~~~

The intent “reserve 2 units” lets Inventory run stock checks, concurrency conflict handling, expiration rules, locked stock checks, allocation rules, and auditing. The API need not expose how inventory tables are structured.

### 9.2. Error Contracts Are Part of Decision Authority

For example, `ReserveStock` may return:
- **RESERVED:** Reservation succeeded; includes `reservationId` and expiration.
- **INSUFFICIENT_STOCK:** Rejected by business rule; immediate retry under identical conditions is usually unhelpful.
- **CONFLICT:** Concurrent state modification; retryable after re-reading/re-evaluating.
- **PENDING:** Request accepted but not yet finished; client must check status via `requestId`.
- **UNAVAILABLE:** Unable to decide right now; must not infer out-of-stock or reserved.

HTTP status codes, error bodies, and semantics must be explicit. Never let clients parse English message strings to infer transactional decisions.

### 9.3. Idempotency and Validity Limits

When networks fail, clients may send the same command multiple times. The command owner must define idempotency:
- Key identifying the request scoped appropriately by caller/tenant/operation.
- Same key with identical payload returns the prior outcome or matching state.
- Same key with different payload must be handled under a conflict policy.
- Published key-retention window when needed.
- Side effects such as emitting messages or calling payment providers must also be guarded within their corresponding boundaries.

Do not claim system-wide “exactly once” just because a message broker advertises a similarly named feature. Effects spanning multiple datastores, HTTP calls, and external providers require explicit deduplication and reconciliation.

### 9.4. Contract Semantics Matter More Than DTOs

A DTO containing `status`, `amount`, or `version` fields is not enough. API users need to know:
- Is `amount` in minor units or standard currency units?
- Is `status` finally confirmed or only locally accepted?
- Is `createdAt` decided by client or server?
- Is a newly created record immediately visible on query endpoints?
- Can the process end in an undetermined state?
- What happens when multiple cancel commands arrive for the same transaction?

OpenAPI, AsyncAPI, or schema registries help describe structure; business rules still require prose specification and test cases.

## 10. Event Contracts and Ownership of Derived Data

### 10.1. Events Should Not Be Raw Table Replicas

A common design flaw is using events to replicate every column of an internal table: every schema change breaks a batch of consumers. Events should tell consumers **useful business facts** and the minimal data the contract permits them to depend on.

For instance, `OrderConfirmed` can contain `orderId`, `version`, timestamp, customer reference, and data needed for agreed use cases. Sensitive fields or unrelated internal structures should be excluded; consumers needing more data can request them through another contract or controlled additions.

### 10.2. Who Has Authority to Publish Events?

A helpful rule: whichever service has authority to conclude a fact should be the **trusted publishing source** for that fact.

- Payment publishes `PaymentCaptured` after transaction state satisfies criteria.
- Inventory publishes `StockReserved` when reservation rights are granted.
- Order publishes `OrderConfirmed` when the order meets confirmation criteria.
- Notification publishes `NotificationDelivered` when delivery evidence satisfies the contract definition.

An intermediary service may forward, aggregate, or transform events for integration purposes, but must clearly identify the **source event**, **authority**, and transformation rules. Avoid “same-named events” independently published by multiple services based on guesses.

### 10.3. Synchronizing Transactions and Message Publishing

If a service writes `OrderConfirmed` to its database and then calls the broker as two separate operations, there is a risk the commit succeeds while the event fails to publish. One way to mitigate this is the **transactional outbox**:

~~~text
Order Transaction:
  1. Check Order state and invariants.
  2. Perform valid state transition.
  3. Write outbox record with eventId and contract payload.
  4. Commit in the same transaction.

Publisher:
  5. Read outbox and forward events to broker.
  6. Mark as published with recovery handling.
~~~

The publisher may emit duplicates if it crashes after the broker ACKs. Consumers must detect duplicates and update read models safely. Outbox solves consistency between local state and publishing intent within a transaction boundary; it does not by itself guarantee every consumer processed the event correctly.

### 10.4. Do Not Let Arrival Order Dictate Business Meaning

For example, `PaymentSucceeded` version 8 arrives before `PaymentPending` version 7; consumers must not let the order “regress.” Contracts should include `aggregateId` and `version` or suitable ordering mechanisms. If events carry **full state snapshots**, consumers can ignore lower versions. If events are **deltas** dependent on prior sequence, consumers must ensure complete replay or redesign how updates are applied.

Also distinguish events from **different aggregates**: do not expect global ordering if the broker only guarantees ordering within a single key/partition.

## 11. Evolving Contracts Without Forcing Synchronized Deployments

Contract ownership grants autonomy only when APIs/events have an evolution path allowing clients and servers to run different versions across a transition period.

### 11.1. Usually Compatible Changes

Depending on the contract and consumer parsers, examples include:
- Adding optional fields with clear defaults/semantics.
- Adding new endpoints without changing existing ones.
- Adding a new schema/event version with a consumer migration path.
- Preserving old behavior while introducing a new command.

However, “adding a field” is not always harmless. Consumers using strict parsers, exhaustive enum switches, signature checking, or payload size limits may break. **Compatibility must be verified against real consumers**, not assumed from a vague rule of thumb.

### 11.2. Potentially Breaking Changes

Examples:
- Renaming or deleting a field that clients use.
- Changing number types to strings or changing currency units.
- Changing `status` meaning from “request received” to “completed.”
- Adding an enum value that consumers treat as invalid.
- Turning a previously idempotent endpoint into one causing multiple side effects.
- Changing event ordering or semantics that consumers rely on.

These are changes to the **observable contract**, even when the JSON schema remains valid.

### 11.3. The Expand – Migrate – Contract Process

For changes affecting consumers:
1. **Expand:** Provider supports both old and new simultaneously, or adds new fields/endpoints.
2. **Migrate:** Consumers switch gradually; backed by contract tests, canaries, and live monitoring.
3. **Contract:** Remove the old path only after meeting deadlines and proving relevant consumers have migrated.

Example: replacing `displayName` with `legalName` and `preferredName`:
- Initially keep returning `displayName` as before while adding the two new fields.
- Consumers update to understand the two new fields.
- Monitor remaining callers of `displayName`.
- Remove the old field once contracts and end-of-support dates are agreed upon.

For internal database schemas, also maintain code-schema compatibility during rollouts and rollbacks. The data owner decides migrations; consumers must never write migrations directly against another service's schema.

### 11.4. Consumer-Driven Contract Tests

A consumer can publish expectations such as:
- For `ReserveStock` of quantity 2 when available, the response contains `reservationId` and status `RESERVED`.
- For an already-processed request key, resending does not create another reservation.
- During the new schema window, legacy fields retain published semantics.

The provider validates accepted expectations in its pipeline. This verifies the **interface level**; it does not replace business-rule testing, realistic integration testing, or production observability during rollout.

## 12. When Services Need Each Other's Data

### 12.1. Synchronous API Calls for Immediate Decisions

Order may need a firm quote before accepting an order. Calling Pricing to obtain a quote is reasonable if the business requires an immediate outcome and the system has clear timeout/fallback policies.

However, avoid chains like:

    API -> Order -> Pricing -> Customer -> Loyalty -> Promotion -> Tax -> Inventory

If every service must be available to return a response, latency and failure probability grow across dependencies. Re-examine whether some rules belong to the same capability, can be folded into a quote, can use valid snapshots, or can be processed via pending states.

### 12.2. Read Models to Join Data for Display

A “My Orders” page may need Order status, Payment status, and shipping details. There are three typical options:
- **API composition:** A BFF/query service calls the relevant services and combines results at query time.
- **Materialized view:** A consumer builds a dedicated read table from events published by the owners.
- **Hybrid:** Some data are replicated while some are queried when confirmation is needed.

The choice depends on freshness requirements, latency, query scale, and fault tolerance. A BFF can own the **composite experience**, without thereby owning Payment's invariants.

### 12.3. Snapshots for Historical Semantics

An order is finalized with the price, product name, or shipping terms at the time of placement. When Catalog or Pricing changes, historical order records must not mutate automatically if business rules require preserving history. Order owns the **confirmed order snapshot**, while Catalog/Pricing own current state and pricing rules.

This replication is valid when interpreted by timestamp. If a consumer treats a snapshot as the current price source for future orders, ownership is confused.

## 13. Multi-Service Workflows: Accountability, Failures, and Compensation

A cross-service business process has no automatic ACID transaction. When each service owns its data, workflows typically combine multiple local transactions with intermediate states.

Example order flow:

    NEW
      |
      v
    PENDING_STOCK --InventoryRejected--> REJECTED
      |
      | InventoryReserved
      v
    PENDING_PAYMENT --PaymentFailed--> CANCELLING
      |                                |
      | PaymentSucceeded               +-- ReleaseStock --> CANCELLED
      v
    CONFIRMED

Order orchestrates the flow, yet Inventory remains the sole party granting/releasing reservations, and Payment remains the authority deciding charge results. Stale events arriving late must be blocked by version numbers and valid state transitions.

### 13.1. Compensation Does Not Always Undo Cleanly

If Payment already collected funds yet Order cannot confirm, the appropriate action may be requesting a refund. **Refund** is a new business operation with its own state and effects, not deleting the prior transaction. If an email has been sent, it cannot be reliably “unsent.” Therefore, design reconcilable states and manual handling procedures.

### 13.2. Do Not Confuse Network Errors with Business Rejections

A timeout calling Payment can mean:
- The command was never received.
- The command was received and is still processing.
- Funds were collected, but the response was lost.
- The provider has not yet confirmed the outcome.

Never assume a timeout means `PaymentFailed`. Payment's owner must provide status lookup by `paymentAttemptId` or idempotency key and a safe retry policy.

### 13.3. Who Owns the Final Truth of the Process?

The fact `PaymentCaptured` belongs to Payment. The fact `OrderConfirmed` belongs to Order after combining necessary business conditions. These facts may be recorded at different moments; if a composite screen has not yet received an event, it may lag behind. APIs must represent state accurately enough not to mislead users.

## 14. Extracting Services from Legacy Databases or Monoliths

When starting from a monolith, data and behavior are often intertwined; splitting processes immediately can create circular calls around a shared database. Use a phased transition approach.

### 14.1. Identify Ownership Zones First

Catalog behaviors and tables:
- Which tables have a clear single business owner?
- Which tables are written by multiple modules?
- Which rules are duplicated in controllers, jobs, triggers, or stored procedures?
- Which transactions span multiple business areas?
- Which joins serve real-time business decisions versus reporting only?

The goal is to understand **why** code is coupled, not just count tables.

### 14.2. Build Interfaces Before Moving Data

Route behavior through an owning module/API within the same codebase. For example, replace direct edits to stock columns with `ReserveStock` in the Inventory module. At this stage there may still be one deployment and one database, yet write boundaries are clearer.

An **anti-corruption layer** can translate external models into the current domain's terminology, preventing legacy models from leaking into new services. This is a targeted translation layer, not a dumping ground for all new business logic.

### 14.3. Migrate Write Authority and Read Replicas Under Control

An illustrative path:
1. Standardize the capability's commands and read contracts.
2. Designate the source of truth and enforce writes through the owner.
3. Bring schemas/migrations under the owner's responsibility and revoke cross-module write paths.
4. Where needed, build projections/CDC for consumers that used to query tables directly.
5. Compare old/new results via reconciliation and logs during transition.
6. Shift traffic gradually via feature flags, routing, or the strangler pattern.
7. Remove legacy paths only when no consumers depend on them and recovery paths exist.

Be cautious with dual writes during transition: writing the same change to two databases via two independent commands can cause state divergence. Prefer a single authoritative writer and replayable/reconcilable synchronization. When dual writes are unavoidable, design conflict and recovery policies explicitly.

### 14.4. Do Not Use Infrastructure Separation as the Sole Yardstick

After extraction, real signs of ownership are:
- No direct updates to another service's schema.
- Domain rules and state transitions live at the authoritative service.
- APIs/events are governed and evolved compatibly.
- Services can deploy normal changes without forcing consumers to upgrade simultaneously.
- Failures, stale replicas, and long-running workflows are observed and recovered by an owner.

A separate database that still shares Java entity/domain libraries and forces synchronized deployments is not yet a good boundary.

## 15. Organizational Ownership and Infrastructure Access Control

### 15.1. Product and Operational Accountability Teams

Beyond code models, designate teams/individuals accountable for:
- Correctness of business rules and state.
- Availability of committed APIs/events.
- Response times, capacity, security, and incident response.
- Migration schedules, deprecations, and consumer notifications.
- Recovery runbooks, backfills, and data reconciliation.

One team may own multiple services; one service may require multiple specialists collaborating. However, **final decision authority** for a change and the alert responder must be unambiguous. Avoid “everyone owns it together,” which leaves nobody ultimately accountable.

### 15.2. Ownership Is Control, Not Unlimited Access

Order may be permitted to **read minimal info** from Customer without accessing all personal data. Payment may need payment tokens without granting Order permission to read secrets or cardholder data. Services must hold system privileges under least-privilege principles.

Enforcement measures can include:
- Per-service credentials restricting SELECT/UPDATE/DDL by schema.
- Service-to-service authentication and authorization.
- Tenant scope and user permission checks when handling commands.
- Audit logs for sensitive actions.
- Encryption, retention, and deletion according to applicable requirements.

Data boundaries are trustworthy only when technical permissions block accidental bypasses.

### 15.3. Platform Teams Do Not Replace Business Owners

A platform team may own Kubernetes, CI/CD, observability, secret management, and deployment guidelines. Operating a pipeline does not make the platform team owner of refund policies, Order API contracts, or shipping fulfillment.

Separating **capability ownership** from **shared infrastructure services** prevents operational disputes.

## 16. Service Boundary Evaluation Matrix

Use this table in architecture meetings or proposal reviews:

| Question | Sign of Clear Boundary | Sign Needing Review |
|---|---|---|
| Who decides business logic? | One service holds authority for each key invariant | Multiple services jointly decide one state |
| Who writes canonical data? | Only the owner has logical write authority | Others execute `UPDATE` directly on tables |
| Where are data read from? | Explicit source and consistency level | Consumers query internal schemas arbitrarily |
| What do APIs publish? | Commands/queries with business semantics, errors, outcomes | Exposed CRUD mirroring table columns |
| Who emits events? | Fact owner announces events that occurred | Multiple parties guess and emit identical events |
| How do contracts change? | Compatibility tests and transition phases exist | All consumers must deploy simultaneously |
| Who handles incidents? | Clear owner, metrics, alerts, runbooks | No team takes responsibility |
| How are invariants guarded on network errors? | State machines, timeouts, retries, reconciliation | Timeouts are treated as business outcomes |
| How does Reporting combine data? | Projections/API composition with clear freshness | Reporting modifies source data directly |
| Is immediate physical separation needed? | Release/operational need is evidenced | Split by table count or org chart |

Do not use endpoint, table, class, or repository counts as direct scoring metrics. Evaluate by **clarity of decision authority and independence of change**.

## 17. Common Design Mistakes

### 17.1. “Database per Service” While Schemas Remain Shared

Each service gets its own database on the diagram, yet every service shares a JPA entity library or must add columns in the same release. Data may reside on separate machines, yet **contracts have leaked into internal structures**.

Remedy: Use explicit contract DTOs/events, avoid sharing domain models across services, migrate in phases, and verify compatibility.

### 17.2. Overly Broad Shared Kernel

A common library containing `Customer`, `Order`, `PaymentStatus`, `PricingRules`, and all enums looks like it avoids duplication. In practice, it strips each service of change autonomy.

Share only truly stable pieces, such as common technical utilities or agreed protocols. Do not force bounded contexts to share one business model. Accept **intentional representation duplication** when two domains have distinct meanings.

### 17.3. Pass-Through Services Without Clear Responsibility

A service that merely calls three other services and forwards results, owning no rules, data, or meaningful contracts of its own, may just add network hops. Conversely, a BFF or workflow orchestrator is justified if it owns a clear responsibility such as customer experience or coordination state.

Ask: **If this service were removed, which business decision or responsibility would be lost?** If none, reconsider its necessity.

### 17.4. Consumers Recomputing Provider Rules

Order multiplies quantity by a cached price while bypassing Pricing policies; or Shipping infers “paid” from a positive total column. When rules change, both sides disagree and data become inconsistent.

Remedy: The owner provides quotes, authorizations, reservations, or outcome events with sufficient semantics for consumers to act on.

### 17.5. Events as Disguised RPC

Service A emits `DoPaymentNow` and treats it as `PaymentSucceeded`, or uses a topic full of arbitrary commands to steer Payment's internal logic. Not every message is an event. Distinguish commands requesting action from events stating a fact that has occurred.

### 17.6. Splitting Too Finely Around Every Endpoint

Every controller or table becomes a service. A simple “update name” operation may traverse multiple network calls because rules of the same aggregate are fragmented.

Remedy: Group behavior by invariants and domain models; use internal modules until independent deployment is needed.

### 17.7. Assuming “One Source of Truth” Means All Replicas Always Match

A read model receiving events 2 seconds late is normal if the contract permits it. What is wrong is using that read model as a decision source where up-to-the-moment truth is required, or lacking ways to detect and reconcile stalled replicas.

### 17.8. Contract Versioning as Just a Number in the URL

Adding `/v2` does not guarantee compatibility if business semantics silently shift, errors differ, or consumers lack a migration window. Manage **observable behavior** alongside schemas and versions.

### 17.9. Two Co-Equal Owners for One Decision

When both Inventory and Order hold authority to “confirm stock availability,” outcomes can conflict. Distinguish **preliminary display checks** from **authoritative reservation decisions**. Only one party holds authority over the same invariant within the same scope.

## 18. Validating Ownership with Change Scenarios

To verify boundaries, run observable change scenarios.

**Scenario A — Adding a reservation rejection reason:** Inventory needs to report `STOCK_RESTRICTED`. Check which service updates the rule, adds the field/contract compatibly, and how consumers handle the new reason. If Order must know how to query an internal `restricted_stock` column, the data boundary has leaked.

**Scenario B — Changing payment methods:** Payment adds a new payment gateway. If Order depends only on `ChargePayment`/`PaymentSucceeded` and agreed statuses, Order does not need to understand all gateway-specific statuses.

**Scenario C — Renaming a product:** Catalog changes `displayName`, yet past Orders retain the name snapshot from checkout; historical invoice display should not change automatically when Catalog updates if business rules require a snapshot.

**Scenario D — Running two versions simultaneously:** Provider rolls out a new field while old consumers remain running. Contract tests confirm old consumers keep functioning until the transition period ends.

**Scenario E — Consumer stalled on events:** `OrderConfirmed` is written at the source, yet the projection has not processed it. Alerts, retries, lag monitoring, and reconciliation must exist; projection lag does not grant Notification permission to alter Order's status.

**Scenario F — Database denies cross-schema access:** Revoke write privileges to the Payment schema from Order's credentials. If normal ordering flows keep working through contracts, data ownership is well enforced.

## 19. Suggested Code Structure for a Java Service

For example, an Inventory boundary in a Spring application can be organized by responsibility:

~~~text
inventory/
  api/
    InventoryReservationController.java
    ReserveInventoryRequest.java
    InventoryReservationResponse.java
  application/
    ReserveInventoryUseCase.java
    ReleaseReservationUseCase.java
  domain/
    StockAggregate.java
    Reservation.java
    InventoryPolicy.java
  infrastructure/
    InventoryRepositoryAdapter.java
    OutboxPublisher.java
    InventoryPersistenceEntity.java
  contract/
    InventoryReservedEvent.java
~~~

Directory and class names are illustrative only. Key points:
- **api:** Translates requests/responses into commands and returns contract-compliant errors; does not decide stock logic itself.
- **application:** Orchestrates one use case, local transactions, and required adapters.
- **domain:** Protects rules and states belonging to the capability.
- **infrastructure:** Persists data, talks to brokers, and implements technical interfaces.
- **contract:** Defines what external parties may depend on; never exposes persistence entities as a shared API.

In Java, Payment should not directly import `InventoryPersistenceEntity` and use it to generate tables or schemas. If two services share a technical library, ensure it does not force domain models to change in lockstep.

### 19.1. Ownership-Aligned Use Case Pseudocode

~~~java
public ReservationResult reserve(ReserveInventory command) {
    // Check permissions and validate inputs per policy.
    // Look up an already-processed request by idempotency key if present.

    return transaction.execute(() -> {
        StockAggregate stock = stockRepository.loadForUpdate(command.sku());

        Reservation reservation = stock.reserve(
            command.orderId(),
            command.quantity(),
            command.expiresAt()
        );

        stockRepository.save(stock);
        outboxRepository.append(
            InventoryReservedEvent.from(reservation)
        );

        return ReservationResult.from(reservation);
    });
}
~~~

This is Java pseudocode illustrating responsibility, not a complete production-ready Spring/JPA method. Race conditions, transaction isolation, unique constraints, idempotency protection, clocks, expiration policies, and transaction failures must be implemented according to the actual datastore and business rules.

Order only uses published commands/results; it never calls Inventory's repository directly and never decides reserveable quantities on its own.

## 20. Hands-On Exercise: Designing Boundaries for an Online Learning Platform

A platform has three functional groups:
- **Enrollment:** Enrolls students into courses and reserves seats.
- **Billing:** Calculates fees, issues invoices, collects payments, and processes refunds.
- **LearningProgress:** Records learning progress and completion criteria.

Currently all three share the `student`, `course`, `enrollment`, `invoice`, and `progress` tables. The frontend team calls a single `PATCH /students/{id}` API to edit multiple fields directly. When a customer pays, the system updates `invoice.status`, `enrollment.status`, and `student.active` in one transaction.

### Requirements

1. Write a one-sentence description of the behavior each service must own. State at least one invariant per capability.
2. Assign owners to each piece of data: student profile, course seat capacity, enrollment record, invoice, payment status, and learning progress. If two owners exist for seemingly same-named data, explain the semantic difference.
3. Design commands/events between Enrollment and Billing. Specify who emits `PaymentSucceeded`, who decides `EnrollmentActivated`, and the state while payment is pending.
4. Propose how to replace the generic `PATCH` API with intent-expressing contracts so the frontend cannot directly edit unauthorized status fields.
5. Describe how the “My Courses” dashboard can use a read model while still indicating syncing states.
6. Propose incremental steps to move from a shared database to isolated write authority, handling transition data and compatible deployment phases.
7. Write at least three tests proving services no longer depend on each other's internal tables.

### One Possible Approach

Enrollment can own enrollment status, seat limits, and activation criteria, while Billing owns payment collection requests and invoices. When Billing confirms successful payment, Enrollment processes the event/outcome and decides to activate the enrollment per its own rules; it does not write invoices directly. LearningProgress receives confirmation that the student is eligible to participate and manages progress, without reversing payment transactions.

A dashboard table can be a read model fed by Enrollment and LearningProgress; a lagging replica does not grant permission to rely on display state to bypass access checks when a student opens gated content.

## 21. Architecture Decision Record (ADR) Template

Use a short template for each key boundary:

~~~text
ADR: Ownership of <capability>

Context:
- Business rules and change scenarios:
- Related systems/teams:

Behavior Ownership:
- Commands and decisions:
- Invariants:
- What does NOT belong to this service:

Data Ownership:
- Source of truth, aggregate/schema:
- Who has write authority:
- Snapshots/read models/replicas:
- Consistency level and reconciliation policy:

Contracts:
- API commands and queries:
- Published events / consumed events:
- State semantics, errors, idempotency, and ordering:
- Versioning/deprecation policy:

Dependencies:
- Required synchronous calls:
- Asynchronous steps:
- Handling timeouts, retries, duplicate events, or network loss:

Operations:
- Owner, alerts, and runbooks:
- Testing and transition strategy:
- Criteria to verify independent release:

Alternatives Considered and Why Not Chosen:
Risks, Assumptions, and Review Date:
~~~

## 22. Principles to Remember

- **Behavior has an owner:** Rules and invariants must be decided where authority resides, not scattered across clients, gateways, or consuming services.
- **Data has an owner:** Designate where canonical state is written, while replicas, snapshots, and projections serve specific purposes with appropriate freshness contracts.
- **Contracts have an owner:** APIs and events must express business meaning, states, and errors; changes require compatibility paths, not merely DTO edits.
- **Coordination is not usurpation:** An orchestrator can manage workflow progress while child services still decide their own domain logic and data.
- **Replicas are not default decision sources:** Display views may lag; invariants must be enforced at the point of action.
- **Independence is testable:** Changing rules, migrating schemas, deploying a new version, or delaying a consumer are all tests that expose leaking boundaries.
- **Boundaries evolve with need:** Start with modules having clear ownership in a modular monolith, then extract services when benefits and operational maturity are solid.
