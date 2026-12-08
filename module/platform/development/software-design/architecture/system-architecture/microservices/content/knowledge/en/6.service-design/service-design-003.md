# Designing APIs Around Business Behavior and Responsibilities in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Service Design.  
> **Goal:** Design API boundaries that faithfully reflect each service's capabilities, behaviors, rules, and ownership; avoid turning Microservices into mutually coupled CRUD services; and establish clear contracts for callers, data, and error scenarios.

## 1. From “Every Service Has a Data Table” to “Every Service Owns a Capability”

In Microservices, an API is not just a collection of URLs for accessing data. An API is a **business contract** published by a service: what capabilities the service offers, what requests it accepts, what it guarantees, when it rejects, and what state it returns as an outcome.

For example, an e-commerce application has these capabilities:

- **Catalog:** manages sellable products, descriptions, categorization, and display metadata.
- **Pricing:** determines price quotes according to pricing policies, promotions, and customer eligibility.
- **Inventory:** manages allocatable quantities and stock reservations.
- **Ordering:** manages the order lifecycle, confirmation rules, cancellations, and processing states.
- **Payment:** manages payment requests, transaction outcomes, and reconciliation.
- **Fulfillment:** organizes delivery, shipping, and order completion.

If you build table-centric services like `ProductService`, `OrderTableService`, and `StatusService` and expose endpoints like `updateColumn`, `setStatus`, and `fetchAllRows`, clients end up stitching business logic across multiple services themselves. The system is distributed at deployment time, yet **business rules live in the client or gateway**. A single small change can force many components to update simultaneously.

A behavior-oriented approach asks: **Who has the authority to decide when an order is confirmed? What are the confirmation preconditions? Which service is responsible for protecting those rules?** From there, the API expresses meaningful operations such as **Create Draft**, **Submit Order**, **Cancel Order**, **Confirm Stock Reservation**, and **Request Refund**, rather than letting outsiders mutate arbitrary fields.

Core principle:

> **A service owns a clear set of business responsibilities; the API lets consumers request behaviors within those responsibilities; the service enforces the rules and preserves its own invariants.**

Not every endpoint has to contain a verb. HTTP APIs can use resources and standard methods to represent behaviors; what matters is that the contract accurately expresses business outcomes and prevents consumers from bypassing internal rules.

## 2. Distinguishing Responsibilities, Behaviors, Data, and Endpoints

| Concept | Core Question | Example |
|---|---|---|
| **Business capability** | What does the organization need to be able to do? | Process customer orders |
| **Bounded context** | Within what scope do terms and rules share a unified meaning? | Ordering |
| **Service responsibility** | Who decides and is accountable for the outcome? | Ordering confirms/cancels orders based on state |
| **Aggregate / invariant** | Which rule must be protected whenever data changes? | Delivered orders cannot be cancelled via the standard flow |
| **Command** | What does the consumer want to happen? | Request order cancellation |
| **Query** | What does the consumer want to know? | View order status |
| **Domain event** | What business fact has occurred? | `OrderCancelled` |
| **API contract** | What are the invocation rules, conditions, responses, and errors? | `POST /orders/{id}/cancel` |
| **Transport** | Over which protocol is the contract delivered? | HTTP/JSON, gRPC, message broker |

One endpoint does not equal one capability. A single capability may expose multiple commands, queries, and events. Conversely, having many CRUD endpoints does not prove a service owns independent business responsibilities.

### Example Breakdown

**Ordering owns:** order IDs, lifecycle state, item snapshots, locked-in order totals per rules, cancellation eligibility, and transition history.

**Inventory owns:** available stock levels, reservations, reservation releases, and allocation policies.

**Payment owns:** authorization/capture/refund, transaction idempotency, payment provider states, and reconciliation.

Ordering can ask Inventory to reserve stock and Payment to process charges, but **it must not directly update the reservation or transaction tables of those two services**. Ownership of data and rules always travels together with the authority to expose behavior.

## 3. Start Designing from Use Cases, Not URLs or Tables

To design a service's API, gather real business scenarios:

1. **Actor:** which user or system initiates the request?
2. **Intent:** what outcome does the caller want in business language?
3. **Preconditions:** what conditions must hold before the operation?
4. **Invariants:** which rules must never be broken?
5. **Outcome:** on success, what is guaranteed to have happened?
6. **Failure modes:** on failure, what do errors mean and can they be retried?
7. **Ownership:** which service has the data and authority to decide?
8. **Consistency:** must the result be immediate, or can it be eventually consistent?
9. **Observability:** how do we verify the behavior works properly in production?
10. **Consumers:** who uses the contract, and at what cadence do they change?

Example use case: **Cancel Order**:

| Item | Description |
|---|---|
| Actor | Customer owning the order or authorized staff |
| Intent | Cancel an order that has not passed the point of no cancellation |
| Preconditions | Order exists, actor is authorized, current state allows cancellation |
| Invariant | Cannot directly cancel an order already successfully delivered |
| Outcome | Ordering records `CANCELLED` or initiates a workflow cancellation request |
| Side effects | May ask Inventory to release reservations and Payment to issue a refund |
| Failure | Unauthorized, not found, state conflict, dependency failure |
| Consistency | Order cancellation status and refund completion may settle at two distinct timestamps |
| Evidence | Order ID, actor, timestamp, operation ID, domain event, trace |

Only from this table should you decide endpoints, requests, responses, and inter-service coordination. If “cancellation succeeded” is still ambiguous, you cannot design the right response merely by picking HTTP `200` or `202`.

## 4. Service Boundaries Based on Decision-Making Authority

A service with well-drawn boundaries typically:

- Has its own **business language**—for example, “reserve stock” in Inventory differs from “confirm order” in Ordering.
- Owns its data and the invariants enforced within its boundary.
- Can change most internal rules without forcing consumers to change.
- Publishes contracts expressing business outcomes rather than exposing internal transactions.
- Has a team or role accountable for building, deploying, and operating it.
- Can tolerate the latency and consistency characteristics of flows crossing its boundary.

**Do not equate a service with a single entity or database table.** The Ordering service can manage `Order`, `OrderLine`, `AddressSnapshot`, `CancellationPolicy`, and state transitions within one boundary. There is no need to create a separate service for each domain class.

### Bounded Contexts and Varying Meanings of the Same Term

The word “Customer” in Sales may mean a shopper placing an order; in Billing, the financial billing party; in Support, a ticket creator. Forcing one shared `Customer` object across all services prevents teams from evolving independently. Each context should define its model and API around its own responsibilities, connecting via explicit contracts and mapping where needed.

Sometimes a single service serves multiple use cases within one boundary; sometimes a bounded context spans multiple deployment units. Do not mechanically enforce “one bounded context = one process.” Boundaries must account for operational, transactional, organizational, and lifecycle requirements.

## 5. Business Behavior Differs from Field Manipulation

Consider the request to **Confirm an Order**.

### Data-Centric Design Prone to Losing Rules

~~~http
PATCH /orders/ord-1024
Content-Type: application/json

{
  "status": "CONFIRMED",
  "totalAmount": 850000,
  "inventoryReserved": true,
  "paymentApproved": true
}
~~~

The consumer supplies the final status and critical facts itself. If the server simply writes those fields, a consumer can bypass validation, spoof stock reservation results, or confirm an order before payment is approved.

### Behavior-Oriented Design

~~~http
POST /orders/ord-1024/submit
Idempotency-Key: 29fc1e7d-e5f1-4a50-9221-51e3e58895b7
Content-Type: application/json

{
  "deliveryOption": "STANDARD",
  "expectedOrderVersion": 3
}
~~~

Meaning: **I request submitting the order for processing under current policies.** Ordering verifies authorization, status, version, input data, and coordination conditions with other contexts. Consumers do not set internal outcome fields directly.

If the whole operation finishes before responding, it can return `200` with the resulting status. If it starts a long-running workflow, return `202 Accepted` with an operation ID to track progress. If the state transition is invalid, return a structured error rather than silently mutating state.

**Takeaway:** an endpoint should express intent, valid inputs, and committed outcomes. The service retains authority over how the outcome is achieved.

## 6. Command, Query, and Event: Three Distinct Contract Types

### Command: Request to Change State or Execute Behavior

Examples:

- `CreateOrderDraft`
- `AddItemToDraft`
- `SubmitOrder`
- `CancelOrder`
- `ReserveStock`
- `AuthorizePayment`
- `RequestRefund`

A command can be rejected due to authorization, state, or rules; an accepted command does not guarantee the workflow has already completed. Commands typically require idempotency and concurrency control because they can produce side effects.

### Query: Asking About State or a Projection

Examples:

- `GetOrder`
- `ListOrdersForCustomer`
- `GetAvailability`
- `FindShipmentsByOrder`

Queries should have clear read semantics, support appropriate pagination/filtering, and avoid unexpected business side effects. Queries do not necessarily read directly from the primary database; a read model can be built from events if the contract permits delayed data updates.

### Domain Event: Notifying That a Fact Has Occurred

Examples:

- `OrderSubmitted`
- `StockReserved`
- `PaymentAuthorized`
- `OrderCancelled`
- `RefundCompleted`

Event names use the past tense and reflect **recorded outcomes**, not imperative instructions sent to a consumer. A message named `"UpdateInventoryNow"` is a command sent over a broker—it does not magically become an event simply because it is transmitted asynchronously.

**CQRS** can separate read and write models when genuinely beneficial, but it does not require two databases or two services. An API can clearly separate commands and queries inside a single service.

## 7. Designing HTTP APIs with Behavior and Standard Semantics

REST-style HTTP fits behavior-oriented APIs well. Choose URIs that represent meaningful resources or operations, and use HTTP methods according to their semantics.

| Business Task | Possible HTTP Form | Meaning |
|---|---|---|
| Create draft order | `POST /orders` | Creates a resource; may return `201 Created` |
| View order | `GET /orders/{orderId}` | Retrieves representation per authorization |
| List customer orders | `GET /orders?customerId=...` | Query with filtering and pagination |
| Edit allowed draft attributes | `PATCH /orders/{id}` | Only fields editable in that state |
| Submit order for processing | `POST /orders/{id}/submit` | Command governed by state-transition rules |
| Cancel order | `POST /orders/{id}/cancel` | Command with preconditions and side effects |
| Check workflow progress | `GET /operations/{operationId}` | Reads status of a long-running operation |
| Request refund | `POST /payments/{id}/refund-requests` | Creates a refund request with its own lifecycle |

There is no need to invent a verb endpoint for every action when a natural resource model expresses it cleanly—for instance, creating an order uses `POST /orders`. Conversely, a business action with multiple preconditions should not be disguised under an arbitrary `PATCH status`.

**Never use `GET` to mutate state.** `GET` must be semantically safe; crawlers, caches, prefetches, or retries may repeat it without user confirmation. `PUT` typically has idempotent semantics when replacing a resource's state; `PATCH` requires well-defined update rules and may not be idempotent. `POST` is not idempotent by default, so critical commands generally need an idempotency key and result-storage mechanism.

### Naming, URIs, and Stability

- Use domain terminology: `orders`, `reservations`, `payment-authorizations`; avoid table names and technical class names.
- Use stable resource IDs in public contracts; do not expose internal keys or assume authorization merely from knowing an ID.
- Use plural nouns and consistent conventions for collections.
- Align URI granularity with ownership rather than mirroring every database join.
- Do not stuff workflow states into vague query parameters like `action=doSomething`.
- Keep semantics stable across backend rewrites; consumers should not care whether a service uses Kafka or a specific database.

For example, `/orders/{id}/items` represents a collection belonging to an order. Still, only allow editing items while the order is in `DRAFT` status and apply proper pricing/promotion rules; a clean URI never replaces domain validation.

## 8. Designing Contracts from Outcomes, Preconditions, and States

A behavior-oriented API must document at least:

| Contract Element | Question |
|---|---|
| Purpose | Which business outcome does the consumer achieve? |
| Actor / permissions | Who is permitted to execute it, and on which objects? |
| Request | Which fields are required, and what are their constraints and meanings? |
| Preconditions | What state, version, or resource conditions must hold? |
| Postconditions | Upon success, what data is guaranteed to be true? |
| Side effects | Which events, external calls, transactions, or notifications may occur? |
| Idempotency | Will retrying after a lost response create extra side effects? |
| Response | Does it return a final result or an operation status? |
| Error model | How are conflicts, validation, authorization, and dependency failures expressed? |
| Consistency | Which results are synchronous, and which are eventually consistent? |
| Versioning | How do older consumers continue working as the contract evolves? |
| Observability | How are operations/traces located and SLOs measured? |

Never describe an API merely as an input/output list. **Business promises** determine how consumers handle responses and retries.

### Contract Template for `SubmitOrder`

**Intent:** a customer submits a valid draft order to initiate the ordering workflow.

**Preconditions:** the order exists; the actor is authorized; status is `DRAFT`; items and delivery option are valid; version matches to prevent confirming a stale draft.

**Immediate outcome:** the request is accepted and an operation is durably recorded, or the workflow completes and the order reaches a deterministic state.

**Final outcome:** `CONFIRMED` if reservation and payment succeed per policy; `REJECTED` or an actionable state if not. Do not promise payment success merely upon accepting the request.

**Retry:** the idempotency key is scoped to actor/tenant, operation, and payload; the same key and payload return the stored outcome or current operation status.

**Errors:** unauthorized, not found, stale version, invalid state, invalid input, rate limit, and transient failures.

## 9. State Models Clarify Valid Behavior

A strong behavioral API is usually grounded in the aggregate's state machine.

Example order lifecycle:

~~~text
               create
                 |
                 v
               DRAFT
                 |
               submit
                 v
          PENDING_PAYMENT
             |        |
      authorized     rejected
             v        v
         CONFIRMED   REJECTED
             |
           fulfill
             v
         FULFILLED

DRAFT -------- cancel --------> CANCELLED
PENDING_PAYMENT -- cancel request --> CANCELLATION_PENDING
~~~

This model is illustrative; actual states and transitions depend on business policy. Key takeaways:

- Commands are defined relative to the **current state**, not just JSON schemas.
- Only specific transitions are permitted; for example, you cannot invoke standard `CancelOrder` after `FULFILLED`.
- Intermediate states may exist while cross-service transactions are still in progress.
- Payment and Inventory states have their own lifecycles; do not collapse every external outcome into a single boolean on `Order`.
- Each transition has explicit postconditions and events, and may require version checks.

Example decision table:

| Current State | Command | Result |
|---|---|---|
| `DRAFT` | `SubmitOrder` | Creates workflow/operation, transitions to `PENDING_PAYMENT` |
| `DRAFT` | `CancelOrder` | `CANCELLED` |
| `PENDING_PAYMENT` | `SubmitOrder` with same idempotency key | Returns existing operation |
| `PENDING_PAYMENT` | `SubmitOrder` with new intent | Conflict or distinct handling per contract |
| `CONFIRMED` | `CancelOrder` | Allowed only if policy permits; may require refund workflow |
| `FULFILLED` | `CancelOrder` | Rejected; direct to return/refund flow |
| `CANCELLED` | `CancelOrder` with prior key | No new side effects; returns prior result |

**Rejecting an invalid command protects invariants**—it is not a system bug. APIs should model conflicts as expected outcomes.

## 10. Protecting Invariants at the Right Owner

An invariant is a condition that must always hold within a protected boundary. For example:

- An order item has a positive quantity and a valid SKU per policy.
- Total amount is calculated from authoritative price sources and locked-in rules.
- An order cannot transition to `CONFIRMED` until required business conditions are met.
- A reservation never allocates more than available stock in Inventory's model.
- A payment idempotency key must never produce two captures for the same transaction.

Clients can pre-validate for better UX, yet **the owning server must re-verify**. Never trust `totalAmount`, `role`, `currentStatus`, or `paymentApproved` supplied by the client as authoritative fact.

One service should never try to enforce another service's invariants by mutating its database. When cross-boundary outcomes are needed, coordinate via APIs/events with intermediate states. If a business requirement genuinely demands a single ACID transaction across multiple attributes, re-evaluate the boundaries: part of the system may have been split too finely.

### Aggregates and Units of Consistency

In DDD, an aggregate is the boundary that holds a set of invariants together within a local transaction. API commands typically operate through an aggregate root or application use case. Not every API needs a one-to-one mapping to an aggregate, but identifying aggregates clarifies **who can modify what, and when**.

Never let multiple services write to the same table out of “convenience.” Shared writes blur ownership, prevent independent schema changes, and fragment invariant enforcement.

## 11. Inter-Service Communication: Ask the Right Owner, Never Micromanage Internals

When Ordering needs to reserve stock, it invokes the behavior owned by Inventory, for example:

~~~http
POST /inventory-reservations
Idempotency-Key: order-ord-1024-reservation-v1
Content-Type: application/json

{
  "orderId": "ord-1024",
  "items": [
    {"sku": "sku-1", "quantity": 2},
    {"sku": "sku-2", "quantity": 1}
  ],
  "expiresAt": "2026-11-11T14:00:00Z"
}
~~~

Inventory decides whether sufficient stock exists, applies policies, and records the reservation. Ordering does not send a command to “set `availableQuantity = 14`” or directly update stock tables. By the same principle, Ordering asks Payment to authorize/capture via its contract, without writing `PaymentTransaction` itself.

**API vocabulary must align with responsibilities:** reserve inventory, release reservation, authorize payment, refund payment, submit order. A service knows what outcome it needs without dictating another service's internal algorithm.

### Avoiding Cross-Service Call Chains Just to Gather Fields

If a Checkout API must call many services merely to assemble fields such as `customerName`, `productName`, `discountAmount`, and `shippingCost`, it creates latency, coupling, and cascading failure risk. Consider:

- Designing responses around client needs (projections) rather than forcing clients into N+1 requests.
- Using API composition at an appropriate layer for read use cases.
- Using event-updated read models when eventual consistency is acceptable.
- Caching or snapshotting reference data when the contract permits.
- Keeping data and invariants that require shared transactions inside a suitable boundary.

Never turn an API gateway into the owner of business rules. A gateway can handle routing, authentication, rate limiting, and lightweight read aggregation, yet decisions such as “can this order be cancelled?” still belong to Ordering.

## 12. When to Choose Synchronous vs. Asynchronous?

| Situation | Appropriate Communication | What to Clarify |
|---|---|---|
| Immediate answer needed to decide response | Sync HTTP/gRPC | Timeouts, deadlines, failure model |
| Accepting a long-running request | Async command via API + operation | `202`, polling/callback, completion SLO |
| Broadcasting a fact that occurred to many consumers | Domain/integration event | Schema version, deduplication, ordering |
| Updating query projections | Event-driven read model | Lag, replay, stale data |
| Requiring immediate transactions across services | Revisit boundaries or design a workflow | Consistency, compensation, failure handling |
| Retryable tasks, long orchestration | Saga/process manager | Idempotency, state, recovery |

Not every command needs HTTP; not every event needs Kafka. Choices must rest on business contracts, latency budgets, reliability, observability, and actual infrastructure.

### A Command Need Not Finish Within One RPC

If Order must wait on Inventory, Payment, and an external provider, it can respond:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-558
Content-Type: application/json

{
  "operationId": "op-558",
  "orderId": "ord-1024",
  "status": "PENDING",
  "statusUrl": "/operations/op-558"
}
~~~

Afterward, the consumer polls:

~~~http
GET /operations/op-558

{
  "operationId": "op-558",
  "status": "SUCCEEDED",
  "result": {
    "orderId": "ord-1024",
    "orderStatus": "CONFIRMED"
  }
}
~~~

If the workflow fails, the operation can return `FAILED` along with a business error code and whether compensation completed or reconciliation is required. The contract must specify operation retention policy, timeout states, webhooks or polling, and idempotency. `202` only means **accepted for processing**, not that the work succeeded.

## 13. Designing Requests and Responses to Reflect Domain Language

### Requests Should Contain Only Data the Caller Is Authorized to Supply

Example creating an Order Draft:

~~~http
POST /orders
Content-Type: application/json
Idempotency-Key: 48a1f99e-687a-4a70-b551-adf29f9800e1

{
  "customerReference": "cust-271",
  "items": [
    {"sku": "book-21", "quantity": 2},
    {"sku": "pen-3", "quantity": 5}
  ],
  "deliveryAddressId": "addr-12"
}
~~~

The client describes intent and selections; it does not pass `status=PAID` or `inventoryReserved=true`. The server verifies that the actor is authorized to use the customer/address, computes required snapshots, persists the draft, and returns the resource.

~~~http
HTTP/1.1 201 Created
Location: /orders/ord-1024
ETag: "3"
Content-Type: application/json

{
  "id": "ord-1024",
  "status": "DRAFT",
  "version": 3,
  "items": [
    {"sku": "book-21", "quantity": 2},
    {"sku": "pen-3", "quantity": 5}
  ],
  "allowedActions": ["ADD_ITEM", "REMOVE_ITEM", "SUBMIT", "CANCEL"]
}
~~~

The optional `allowedActions` field helps UIs render available actions. The server must still check permissions and state when a command executes; `allowedActions` can become stale the moment it is returned.

### Responses Expose Business State, Not Internal Schemas

Prefer fields meaningful to consumers: `orderId`, `lifecycleStatus`, `totals` with currency, `version`, `actions`/`statusUrl`. Avoid returning raw ORM entities, lazy-loading graphs, database column names, confidential provider details, or unstable technical states.

You can use public enums such as **`DRAFT`, `PENDING_PAYMENT`, `CONFIRMED`, `CANCELLED`** with clear definitions and evolution rules. Do not return an opaque numeric code like `17` and expect clients to look up an internal table.

### Data Types

- Money: use decimal strings with currency or clearly documented minor units; avoid binary floats for monetary calculations.
- Time: use ISO 8601/RFC 3339 with offset or UTC, specifying time zones when business rules require them.
- IDs: use stable, opaque formats; do not rely on sequential ordering when security matters.
- Enumerations: document values, the possibility of new values appearing, and consumer behavior on unrecognized values.
- Optional/null fields: distinguish “not provided,” “unknown,” and “not applicable.”
- Collections: document element limits, pagination, sorting, and cursor stability.
- Precision: specify rounding, units, and validation—especially for quantity, weight, and price.

## 14. Error Contracts Must Tell Consumers What to Do

An API error is more than a status code. It must distinguish input errors, authorization, state conflicts, retry risks, and dependency failures.

| HTTP Status | Common Scenario | Consumer Action |
|---|---|---|
| `200 OK` | Command/query completed with a representation | Use the result |
| `201 Created` | Resource created successfully | Follow `Location` or representation |
| `202 Accepted` | Accepted for processing, not yet complete | Track the operation |
| `204 No Content` | Succeeded, no body | Complete per contract |
| `400 Bad Request` | Malformed request syntax/format | Fix the request |
| `401 Unauthorized` | Not validly authenticated | Sign in / obtain token per flow |
| `403 Forbidden` | Authenticated but lacks permission | Do not retry automatically |
| `404 Not Found` | Resource missing or not permitted to be disclosed | Follow permission and error policy |
| `409 Conflict` | State, idempotency, or rule conflict | Refresh state / adjust operation |
| `412 Precondition Failed` | Version/ETag is no longer valid | Re-read and decide again |
| `422 Unprocessable Content` | Syntactically valid input violating semantics | Display business validation error |
| `429 Too Many Requests` | Rate limit exceeded | Retry per policy / `Retry-After` |
| `500 Internal Server Error` | Unexpected server error | Report error, inspect trace |
| `502/503/504` | Upstream error / service unavailable / timeout | Conditional retry with deadline and idempotency |

Choosing among `400`/`409`/`422` depends on published conventions and must be consistent. Do not force every error into HTTP `200` with `success=false` in the body if doing so breaks semantics for observability, caches, client libraries, and retry logic.

Example structured error:

~~~json
{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order cannot be submitted",
  "status": 409,
  "code": "ORDER_NOT_SUBMITTABLE",
  "detail": "The order is already cancelled.",
  "instance": "/orders/ord-1024/submit",
  "correlationId": "2e4d77c9026c"
}
~~~

You can follow Problem Details (RFC 9457) and add appropriate extension fields. Keep the **machine-readable error code** stable; `detail` serves users/investigation and may be localized. Never expose stack traces, SQL, secrets, or cross-tenant data in public responses.

## 15. Idempotency for Behaviors with Side Effects

Clients may retry when a connection drops after sending a request, even if the server already processed it. If every `POST` creates a new side effect, you risk creating two orders, two reservations, or two charges.

**Idempotency** at the business level means re-executing the same intent under a stable identifier produces no unintended duplicate side effects. One way to implement command idempotency in an API:

1. Client generates a sufficiently random **`Idempotency-Key`**, stable for a single intent.
2. Server scopes the key by tenant/actor, operation, and key value.
3. Server computes a normalized request fingerprint per the contract.
4. For a new key: atomically record the processing entry and ensure only one command runs per policy.
5. For the same key + same fingerprint: return the stored result or current operation status.
6. For the same key + different fingerprint: return a conflict error; never silently start a new operation.
7. Define retention, replay windows, crash recovery, and how to handle in-flight requests.
8. For downstream side effects, propagate stable operation IDs/idempotency keys across systems and reconcile ambiguous states.

### Example

~~~http
POST /payments/pay-901/refund-requests
Idempotency-Key: refund-ord-1024-v1
Content-Type: application/json

{
  "amount": "150000.00",
  "currency": "VND",
  "reason": "CUSTOMER_RETURN"
}
~~~

The first call creates the refund request; if the response is lost, retrying with the same key must not create a second refund. **An internal DB transaction does not guarantee exactly-once delivery across the network and payment providers.** You must combine idempotency, transactions, outbox/inbox or provider-supplied mechanisms, plus reconciliation when needed.

Never reuse a fixed key across distinct refund attempts; keys must distinguish different valid **business intents**. Key retention must match retry windows and double-execution risk.

## 16. Concurrency Control and State Versioning

Two consumers might edit the same Order Draft concurrently:

- Device A reads version 3.
- Device B modifies an item, creating version 4.
- Device A tries to `SubmitOrder` based on version 3.

Without concurrency checks, A could confirm contents that no longer match what the user saw. Common approaches:

- **Optimistic locking** in the aggregate and database.
- `ETag`/`If-Match` on HTTP resources where appropriate in the contract.
- `expectedVersion` inside commands with explicit definitions.
- Idempotency keys prevent duplicate processing of the same intent, **not** version conflicts.
- Pessimistic locking or serialized command processing when needed and affordable.

Example:

~~~http
POST /orders/ord-1024/submit
If-Match: "3"
Idempotency-Key: 29fc1e7d-e5f1-4a50-9221-51e3e58895b7
~~~

If the order is currently version 4, return `412 Precondition Failed` or conflict per contract. The consumer re-reads the order and decides whether to proceed; it must not automatically swap `If-Match` to version 4 and resubmit without user approval of the changes.

## 17. Access Control Tied to Business Behavior

APIs must distinguish **authenticated** from **authorized to perform the operation**. Permission to cancel an order may depend on:

- Whether the actor is the order owner or authorized staff.
- Tenant, branch, legal entity, or data scope.
- Order state and age.
- Transaction value or approval thresholds.
- Product category, region, and refund policy.
- Relationship between actor and specific resource.

Do not protect an API solely with a generic role like `ROLE_USER` and allow modifying any `orderId`. That creates a broken object-level authorization risk.

Enforce controls across layers:

1. Gateway authenticates tokens, throttles traffic, and forwards verified identity.
2. Target service checks authorization per resource and action.
3. Domain/application layers ensure callers cannot bypass use-case policies.
4. Service-to-service calls use workload identity, least-privilege scopes, and managed secrets.
5. Audit logs record actor, action, resource, outcome, and correlation ID without excessive sensitive data.

**BFFs, API gateways, and frontends are not trust boundaries for invariants.** The owning service must still verify.

## 18. Data Boundaries: Private Data, Public Contracts

A service owning data does not mean all data is kept secret and never shared. It means authority over **controlled mutations** and invariants belongs to that service.

For example:

- Ordering owns `Order` and its lifecycle, publishing `GET /orders/{id}`, command `SubmitOrder`, and event `OrderSubmitted`.
- Inventory owns `StockReservation`, publishing `ReserveStock`, `ReleaseReservation`, and event `StockReservationSucceeded`.
- Payment owns `Transaction`/`Refund`, publishing `AuthorizePayment` and `PaymentAuthorized`/`PaymentFailed`.

If Reporting needs revenue or order data, it should not join the internal databases of all three services directly. It can build projections from events or use API composition for read needs.

### Contract DTOs Differ from Database Entities

Avoid returning raw ORM entities. Internal column changes, lazy relationships, transaction boundaries, or newly added fields can accidentally become breaking changes. Public DTOs should be tailored to consumer needs and remain stable across the contract lifecycle.

In events, publish only necessary data, enforce schemas/versions, and protect personal data. Never turn events into full-table dumps that couple every consumer to the producer's storage layout.

## 19. Cross-Service Workflows and Sagas

A use case may require participation from multiple services:

~~~text
SubmitOrder
   |
   v
Ordering creates order PENDING
   |
   v
Inventory reserves stock
   |
   v
Payment authorizes amount
   |
   v
Ordering confirms order
~~~

If Payment fails after Inventory has reserved stock, Ordering must request releasing the reservation or trigger compensation per contract. If the release request also fails, the workflow may enter `COMPENSATION_PENDING` and require retries/reconciliation.

A **Saga** organizes a sequence of local transactions and compensating actions—it is not a distributed ACID transaction with automatic rollback. Distinguish:

- **Orchestration:** a process manager holds state and decides the next step.
- **Choreography:** services react to events and collectively form the workflow.
- **Compensation:** a business action that offsets an earlier effect, without always restoring the world to its exact prior state.
- **Timeout/unknown:** unclear whether a step executed; requires lookup and reconciliation.
- **Idempotency:** duplicate messages must not produce duplicate side effects.
- **Versioning:** events and commands evolve over time while in-flight workflows must still complete.

Each service's API should express the behaviors that service owns, while orchestration resides at the boundary accountable for the overall use case. Never build a God Gateway holding all orchestration and business rules simply because it sits in front of every service.

## 20. Event Contracts Must Describe Business Facts

An illustrative integration event:

~~~json
{
  "eventId": "evt-8411",
  "eventType": "OrderSubmitted",
  "eventVersion": 1,
  "occurredAt": "2026-11-11T08:00:00Z",
  "aggregateId": "ord-1024",
  "aggregateVersion": 4,
  "correlationId": "req-a615",
  "payload": {
    "orderId": "ord-1024",
    "customerReference": "cust-271",
    "amount": {
      "value": "850000.00",
      "currency": "VND"
    }
  }
}
~~~

The contract must specify:

- Events are emitted after the business fact is genuinely recorded, often using a transactional outbox so a committed DB write does not lose its message.
- Consumers may receive duplicates, delays, and occasionally out-of-order deliveries; use deduplication, idempotent handlers, or versions/sequences appropriately.
- `eventId` identifies the message; `correlationId` connects execution context; business operation IDs support reconciliation.
- An event belongs to a bounded context; consumers must not assume they can directly mutate the producer's aggregate.
- Event schemas need backward-compatible evolution rules without silently altering old event meanings.
- Retention, replay, PII, and topic/queue access policies must be defined.
- Eventual consistency and data lag must be reflected in read APIs when users might see out-of-sync data.

**An event does not replace a contract.** A message broker and a topic name alone do not tell consumers what to do on stale, duplicate, or missing messages.

## 21. OpenAPI as a Testable Contract

OpenAPI describes paths, methods, schemas, auth, errors, and responses so clients, servers, and tooling share one understanding. A concise example for an asynchronously processed command:

~~~yaml
openapi: 3.0.3
info:
  title: Ordering API
  version: 1.0.0
paths:
  /v1/orders/{orderId}/submit:
    post:
      operationId: submitOrder
      summary: Submit a draft order for processing
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
      responses:
        '202':
          description: Command accepted for asynchronous processing
          headers:
            Location:
              description: Status resource for this operation
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OperationAccepted'
        '409':
          description: Invalid business state or idempotency conflict
        '412':
          description: Order version precondition failed
        '422':
          description: Business input rejected
        '401':
          description: Authentication required
        '403':
          description: Action forbidden
components:
  schemas:
    OperationAccepted:
      type: object
      required: [operationId, orderId, status, statusUrl]
      properties:
        operationId:
          type: string
        orderId:
          type: string
        status:
          type: string
          enum: [PENDING]
        statusUrl:
          type: string
~~~

This OpenAPI snippet intentionally illustrates only one operation; a real system must add request schemas if there is a body, auth schemes, error representations, security requirements, `404`/`429`/`5xx`, and full workflow documentation. In particular, **business guarantees** must be documented in operation descriptions and architectural docs rather than expecting schema types to convey every rule.

### Where Is Contract-First Useful?

Designing the contract before or alongside implementation helps:

- Product, engineering, and consumers align on operation semantics.
- Avoid exposing internal schemas auto-serialized by frameworks.
- Mock clients and test integrations before the backend is finished.
- Generate documentation and detect schema drift.
- Review breaking changes as consumer-impacting changes.

Contract-first does not mean every endpoint is frozen forever before understanding the domain. Specifications should evolve alongside use cases and operational evidence.

## 22. Java/Spring Boot Example: Thin Controller, Behavior-Owning Use Case

One way to layer the Ordering service:

~~~text
HTTP Controller
    |
    v
Application Use Case (SubmitOrder)
    |
    v
Domain Model / Aggregate (Order)
    |
    +--> Repository interface
    +--> Outbox/Event publisher interface
    +--> External capability ports
~~~

The controller decodes HTTP, extracts identity, idempotency key, and version, and builds a command. The application use case manages transactions, coordinates local operations, and invokes the domain. The aggregate enforces invariants. Adapters execute persistence and integrations.

Illustrative structural example (omitting domain types, exception mapping, and security config):

~~~java
@RestController
@RequestMapping("/v1/orders")
final class OrderController {
    private final SubmitOrderUseCase submitOrderUseCase;

    OrderController(SubmitOrderUseCase submitOrderUseCase) {
        this.submitOrderUseCase = submitOrderUseCase;
    }

    @PostMapping("/{orderId}/submit")
    ResponseEntity<OperationAccepted> submit(
            @PathVariable String orderId,
            @RequestHeader("Idempotency-Key") String key,
            @RequestHeader("If-Match") String expectedVersion,
            Principal principal) {

        SubmitOrderCommand command = new SubmitOrderCommand(
                orderId,
                principal.getName(),
                key,
                expectedVersion
        );

        OperationAccepted accepted = submitOrderUseCase.execute(command);

        return ResponseEntity
                .accepted()
                .location(URI.create(accepted.statusUrl()))
                .body(accepted);
    }
}
~~~

Supporting types needed in the service, for example:

~~~java
record SubmitOrderCommand(
        String orderId,
        String actorId,
        String idempotencyKey,
        String expectedVersion
) {}

record OperationAccepted(
        String operationId,
        String orderId,
        String status,
        String statusUrl
) {}

interface SubmitOrderUseCase {
    OperationAccepted execute(SubmitOrderCommand command);
}
~~~

The essence does not lie in Spring annotations:

- The use case verifies identity and authorization per resource and business rules.
- Idempotency records are handled safely against concurrent duplicate calls.
- The repository uses optimistic locking or consistent coordination mechanisms.
- The domain rejects invalid transitions.
- The transaction persists state and outbox atomically if emitting events.
- Async steps have operation state, retry policies, reconciliation, and observability.
- An exception handler maps meaningful errors to HTTP statuses matching the contract.

Do not put all preconditions, Payment calls, DB operations, and status changes directly inside the Controller. The HTTP adapter must stay thin so business logic can be called from REST, event consumers, or batch jobs under the exact same rules.

## 23. Build APIs Around “Behavior,” Not One Endpoint per UI Button

The opposite mistake is creating an endpoint for every UI button: `/clickPay`, `/onBlueButton`, `/doCheckoutFromMobile`. UIs change constantly, and different clients can offer different experiences.

Business behavior must have **stable semantics** independent of screen layout. For example:

- “Request payment” can originate from web, mobile, or back-office.
- “Cancel order” relies on rules of the order lifecycle, not on which screen is open.
- “Create shipment” is a Fulfillment capability, not an admin UI's “Print Slip button.”

When different clients require tailored data views, a BFF or projection can optimize read responses. Even then, core commands should follow business intent, maintain unified contracts, and remain under the service owner's control.

## 24. Tailor Read APIs to Needs Without Erasing Ownership

Read requests often need aggregated views: an order page wants items, prices, payment status, and shipping status. Several options exist:

| Approach | When Suitable | Trade-off |
|---|---|---|
| Synchronous API composition | Few dependencies, acceptable latency, fresh data needed | Fan-out, timeouts, cascading failures |
| BFF | Different UI clients require distinct representations | Extra mapping and operational layer |
| CQRS read model | Complex queries, heavy read load, lag tolerated | Event lag, replay, monitoring |
| Cache/snapshot | Rarely changing data or explicit freshness policy | Invalidation, stale information |
| Co-locating data in one boundary | Tightly coupled invariants and lifecycles | Larger service, fewer distributed transactions |

Do not force consumers into N+1 service calls just to render a screen. Yet do not merge all data into one giant unowned API either. Clarify consumers, freshness requirements, ownership, and how projections are maintained.

For queries backed by event-driven projections, responses can include `updatedAt` or `dataVersion` so consumers understand data may lag. Never let the UI assume everything updates instantaneously when the backend is eventually consistent.

## 25. Versioning and Compatibility Strategy

APIs evolve. Independent change is a major promise of Microservices, achievable only when providers and consumers follow compatibility rules.

### Usually Compatible Changes

- Adding optional response fields when consumers tolerate unknown fields.
- Adding new endpoints or queries.
- Relaxing certain request constraints while preserving prior semantics.
- Improving internal implementation or storage without altering the contract.

### Changes That Risk Breaking Consumers

- Renaming or removing fields currently in use.
- Changing data types, units, precision, or business meanings.
- Adding enum values when consumers use exhaustive switches without fallbacks.
- Changing success semantics from “completed” to “accepted for processing” without a new version/contract.
- Changing a state conflict from `409` to `200` when clients rely on status codes.
- Making a new request field mandatory without a default, or retiring an old version too early.
- Changing idempotency, retry, or event-ordering semantics.

### How to Evolve Safely

1. Publish contracts and maintain visibility into active consumers.
2. Add new schemas/fields/endpoints while preserving old semantics during transition.
3. For events, publish versioning/compatibility policies and guidelines for handling unknown fields.
4. Use contract tests and canaries to verify callers keep working.
5. Collect telemetry on usage of older versions.
6. Announce deprecation/sunset policies and migration timelines.
7. Remove old contracts only once evidence shows no active consumers remain.

A `/v1` URL does not guarantee compatibility on its own. Major semantic shifts require explicit versioning, whereas many evolutions can stay additive. Prioritize semantic stability and clear evolution agreements over bumping versions on every field addition.

## 26. Contract Testing and Behavioral Testing

Unit-testing a Controller for HTTP `200` is not enough to validate a responsibility-driven API. Testing layers:

| Test Type | What It Must Prove |
|---|---|
| Domain tests | Invariants and state transitions are correct |
| Application use-case tests | Authorization, idempotency, transactions, and events are correct |
| HTTP API tests | Method, status, schema, headers, and error mapping |
| Consumer-driven contract tests | Provider satisfies real consumer expectations |
| Integration tests | DB, broker, auth, and upstream adapters interact properly |
| Workflow/Saga tests | Success, per-step failures, compensation, and retries |
| Concurrency tests | Parallel commands do not break invariants |
| Resilience tests | Timeouts, lost responses, duplicate events, queue lag |
| Security tests | Resource authorization, tenant isolation, secret exposure |
| Observability tests | Error codes, traces, metrics, and operation IDs are investigable |

Examples for `SubmitOrder`:

- Valid `DRAFT` → creates exactly one operation and expected state transition.
- `DRAFT` missing items → fails per contract, emits no `OrderSubmitted`.
- `CANCELLED` → `409`, mutates no data.
- Duplicate key + identical payload → returns same operation, creates no new side effects.
- Duplicate key + different payload → conflict.
- Stale version → `412`/`409` as defined, does not confirm a stale snapshot.
- Inventory timeout after successful reservation → supports lookup and compensation/reconciliation.
- Payment event delivered twice → does not confirm order twice.
- User from another tenant → cannot read or modify order.
- Older consumer version → does not break when response adds a field.

Testing only the happy path misses the exact edge conditions that make Microservices difficult to operate.

## 27. Measuring APIs by Behavior, Not Just HTTP Throughput

System metrics like request count, p95, p99, and 5xx rate are necessary, yet they do not capture business correctness. Command APIs should emit additional signals:

- Counts of `SubmitOrder` accepted, succeeded, rejected by rules, and failed technically.
- Duration from accepted to confirmed/rejected.
- Rates of idempotency replays, key conflicts, and retries.
- Count of `PENDING` operations exceeding thresholds and pending compensations.
- Rate of unknown payment outcomes, reconciliation cases, and case closure times.
- Rate of cancellations rejected due to invalid state.
- Event publish lag, consumer lag, and dead-letter volumes.
- Contract violations and breaking changes detected.
- Error distribution by tenant/operation **with cardinality and privacy controls**.
- Share of consumers still calling deprecated versions.

A useful SLO might be “99.9% of valid `SubmitOrder` requests are durably accepted,” alongside a separate SLO “99% of workflows reach confirmation or explicit rejection within 10 seconds.” Never merge acceptance latency and business completion latency into one number.

**Trace IDs** help investigate technical paths; **operation IDs** and **domain object IDs** trace business outcomes. Log all three where appropriate, and avoid putting personal data into high-cardinality metric labels.

## 28. Change Governance Across Teams

In a multi-team organization:

- Service teams own domain rules, API contracts, internal schemas, and operations.
- Consumer teams can propose contracts or state needs, without directly altering a provider's DB.
- Platform teams provide shared standards for auth, tracing, deployment, rate limits, SDKs, or schema registries.
- Architecture reviews focus on cross-boundary changes, breaking changes, and major risks; avoid becoming a bottleneck for every field.
- Product owners define workflow semantics, partial-success handling, and user-facing error policies.

A service catalog should capture: responsibilities, owner/on-call, upstream/downstream dependencies, API/event contracts, versions, SLOs, security scopes, deprecation policies, and incident docs.

Shared standards should align cross-service concerns such as error shapes, correlation IDs, authorization, retry semantics, idempotency, and versioning. Inside its boundary, each team chooses its own implementation as long as it honors the contract.

## 29. Comparing Table-Driven Design with Behavior-Driven Design

| Concern | Coupling-Prone Design | Responsibility-Driven Design |
|---|---|---|
| Confirm order | Arbitrary `PATCH status=CONFIRMED` | `SubmitOrder`, domain checks rules and state |
| Reserve stock | Client edits DB quantity | Inventory `ReserveStock` with contract |
| Payment | Ordering writes `paymentSuccess=true` | Payment `AuthorizePayment` and confirms outcome |
| Cancel order | `DELETE /orders/{id}` to “cancel” | `CancelOrder` with state, refund, audit |
| Screen query | UI calls every service field by field | BFF/read projection tailored to use case |
| Errors | HTTP `200` with arbitrary text string | Stable error codes, meaningful statuses |
| Retries | Blindly retry every `POST` on timeout | Idempotency keys, deadlines, and reconciliation |
| Authorization | Checking only roles at gateway | Service verifies actor + resource + action |
| Schemas | Serializing raw ORM entities | Public DTOs independent of storage |
| Events | `“UpdateOrderNow”` via queue | `OrderSubmitted`/`OrderCancelled` as facts |
| Evolution | Shared DB edits, lockstep deploys | Contract versioning, migration, consumer tests |

Behavior-driven design does not mean maximizing the number of operations. It clarifies **intent, authority, and outcomes** so implementations can change without consumers needing to understand internal logic.

## 30. Anti-Patterns to Recognize

### 30.1. Anemic CRUD Services

Services merely wrap database tables while all business rules live in the API gateway or clients. Consequence: invariants are hard to protect, network calls multiply, and constant cross-team edits are needed.

**Fix:** group responsibilities by capability, place commands/use cases in the owning service, and let the server decide state transitions.

### 30.2. Shared Databases and Shared Writes

Two services update the Order/Payment tables together because “joining is convenient.” Consequence: blurred ownership and schema migrations requiring simultaneous deploys.

**Fix:** assign an owner per dataset, share via APIs/events/projections, and migrate write authority gradually under a safe plan.

### 30.3. God Gateway or Unowned Orchestration

The gateway knows every business rule of Order, Payment, and Shipping. Every domain change forces edits in one shared bottleneck.

**Fix:** return invariants to responsible services, put orchestration in a use-case process manager/owner, and keep the gateway focused on infrastructure.

### 30.4. Chatty APIs

One screen or command requires dozens of RPCs to fetch individual fields, causing fan-out, tail latency, and long dependency chains.

**Fix:** design projections/read models, choose use-case-aligned granularity, batch data, or shift to async when the contract allows.

### 30.5. APIs Directly Exposing ORM/Database Internals

Consumers depend on column names, lazy relationships, or internal SQL schemas.

**Fix:** explicit DTOs and contracts, mapping inside the service, and versioning independent of storage.

### 30.6. Fake Success on Incomplete Workflows

An API returns `200` “paid” merely because a message was published, even though the provider has not processed it yet.

**Fix:** return `202`/`PENDING` with operation tracking, and publish completion semantics separately.

### 30.7. Async Without Idempotency

A duplicate event reserves, captures, or refunds twice.

**Fix:** event IDs, inbox deduplication, stable business keys, outbox, and reconciliation.

### 30.8. Ambiguous Authorization and Cancellation Semantics

Knowing an ID lets a client cancel anything, or `DELETE` is used on transactions that require an audit trail.

**Fix:** resource authorization + domain state machine; `CancelOrder` or `CancellationRequest` with clear semantics.

### 30.9. One Endpoint per UI Button

Operation names mirror frontend layout rather than business concepts.

**Fix:** use ubiquitous language, business capabilities, and API representations suitable for multiple clients.

### 30.10. Versioning Conventions Kept Only in One Person's Head

The provider alters a contract and consumers discover it in production.

**Fix:** contract registries, consumer tests, deprecation policies, and version-usage telemetry.

## 31. Step-by-Step Method for Behavior-Oriented API Design

### Step 1 — Gather Business Scenarios

Interview domain experts, product, support, and operations. Write statements of “who wants to do what, under which conditions, and what constitutes success.” Event Storming can help surface commands, events, and decision points.

### Step 2 — Define Boundaries and Owners

Build a capability map and bounded contexts. Record which service has decision authority, owns data, enforces transaction boundaries, and holds downstream dependencies. Until ownership is clear, do not lock down endpoints.

### Step 3 — Model States and Invariants

For each aggregate/use case, sketch state transitions and validations. Separate internal invariants (protectable atomically) from cross-service workflows (requiring eventual consistency, orchestration, and compensation).

### Step 4 — Write Business-Level Contracts

Use a structured template: intent, actor, preconditions, request, outcomes, errors, idempotency, consistency, latency, and security. Name commands, queries, and events in domain language before choosing transports.

### Step 5 — Choose Transport and Schemas

Pick HTTP/gRPC/events per interaction. Define URIs/methods/statuses; design DTOs, error codes, pagination, authentication, resource IDs, versioning, and correlation IDs.

### Step 6 — Finalize Failure Semantics

On timeout, could side effects already have occurred? If a dependency fails, is there a valid fallback? If messages duplicate or arrive out of order, what must consumers do? If workflows are long, how do clients track operations? Put all of these into the contract.

### Step 7 — Validate with Consumers

Have consumers exercise creation, updates, state conflicts, retries, duplicate calls, auth, and stale data. Run contract tests and integrate against sandboxes or stubs. Ensure clients can process responses without knowing internal DB layouts or algorithms.

### Step 8 — Deploy and Measure

Keep domain validation inside the owning service; deploy with metrics, traces, business outcome metrics, feature flags, and migration plans. Monitor contract error rates, latency, completion SLOs, and consumer changes. Re-evaluate as capabilities or workflows evolve.

## 32. API Responsibility Card Template

Use for each significant behavior:

~~~text
Service: Ordering
Owner: Order domain team
Capability: Order lifecycle management
Operation: SubmitOrder
Actor: Customer / authorized staff
Business intent: Start order confirmation workflow
Endpoint: POST /v1/orders/{orderId}/submit
Preconditions:
  - Actor may submit this order
  - Order is DRAFT
  - Items and delivery choices are valid
  - Version/precondition matches
Inputs:
  - orderId
  - delivery option (when needed)
  - idempotency key
  - expected version
Immediate outcome:
  - 202 PENDING with operationId, or a documented final result
Final outcomes:
  - CONFIRMED
  - REJECTED
  - REQUIRES_RECONCILIATION
Errors:
  - Not found / forbidden
  - Invalid state / stale version
  - Invalid business input
  - Dependency temporary failure
Consistency:
  - Local state atomic
  - Cross-service steps eventually consistent
Idempotency:
  - Replay same intent does not create duplicate side effects
Events:
  - OrderSubmitted
  - OrderConfirmed / OrderRejected
Observability:
  - requestId, operationId, orderId
  - accepted rate, completion time, business outcome
Versioning:
  - additive contract evolution, consumer tests
~~~

This card can sit alongside OpenAPI and ADRs. It prevents an API that looks valid in HTTP from omitting its business promises.

## 33. Exercise: Fixing a Flawed Design

A team designed the following endpoints:

~~~http
GET   /order-service/getOrderRow?id=123
POST  /order-service/setStatus
POST  /payment-service/updatePaymentFlag
POST  /inventory-service/updateQuantity
GET   /gateway/checkoutAndChangeEverything
~~~

The frontend calls `updateQuantity` to reduce stock, `updatePaymentFlag` to mark payment complete, and then `setStatus` `CONFIRMED`. If the third call fails, states diverge.

**Task:** propose safer boundaries and contracts.

### Suggested Solution

**Step A — Identify owners:** Inventory manages reservations, Payment manages authorization/capture, and Ordering manages order state. Do not let the frontend directly mutate statuses or quantities owned by another domain.

**Step B — Behavior-based commands:** the frontend only sends `SubmitOrder` to Ordering. Ordering creates an operation and coordinates `ReserveStock`/`AuthorizePayment` through the owners' contracts.

**Step C — Workflow:** if Payment fails, Ordering requests releasing the reservation or enters a reconciliation-needed state. Use idempotency keys and outbox/inbox where necessary. Never assume a network call always succeeds.

**Step D — Experience:** the frontend receives `202 PENDING` and tracks the operation, or receives a final result if guaranteed within the deadline. Never display “paid” while state is `UNKNOWN`.

**Step E — Reading data:** `GET /orders/{id}` returns meaningful state; if aggregated Payment/Shipment details are needed, use a projection designed for the order page.

**Step F — Testing:** duplicate `SubmitOrder` calls, provider timeout after side effect, version conflicts, cross-tenant actors, and compensation failures.

Open question for discussion: if the business requires Payment and Order to commit atomically in under 100 ms, should they be split into two separate databases/services? Re-examine consistency requirements, domain boundaries, and distributed coordination overhead before deciding.

## 34. Pre-Approval Checklist for a New API

### Boundaries and Behavior

- [ ] The operation expresses the actor's intent in business language.
- [ ] An owner with authority to decide the outcome is identified.
- [ ] Invariants are enforced in the appropriate service/aggregate.
- [ ] Public contracts do not expose ORM entities or internal schemas.
- [ ] Consumers are never required to manipulate another service's state or DB directly.
- [ ] Granularity avoids both chatty calls and God services.
- [ ] A state machine defines valid and invalid commands.

### Contracts and Data

- [ ] HTTP methods, URIs, and status codes match semantics.
- [ ] Requests include only inputs the actor is permitted to supply.
- [ ] Responses distinguish accepted, completed, rejected, and unknown outcomes.
- [ ] Stable error codes exist for rule conflicts, permissions, and transient failures.
- [ ] Version/concurrency preconditions exist where needed.
- [ ] Idempotency is clear for commands with side effects.
- [ ] Money, time, IDs, enums, optional/null semantics, and pagination are defined.
- [ ] API/event schemas have evolution and deprecation rules.

### Distribution and Security

- [ ] Sync/async dependencies are chosen based on the contract.
- [ ] Retries, deadlines, timeouts, and cancellations do not create duplicate side effects.
- [ ] Cross-service workflows define states, compensation, and reconciliation.
- [ ] Events handle duplicates, lag, ordering, replays, and versioning.
- [ ] Resource-level authorization and tenant isolation are enforced.
- [ ] Service-to-service identity, secret handling, and auditing are appropriate.

### Operations and Consumers

- [ ] OpenAPI/event contracts are easily accessible.
- [ ] Contract tests and key state-transition tests exist.
- [ ] Metrics track business outcomes beyond HTTP `2xx`/`5xx`.
- [ ] Correlation IDs, operation IDs, and runbooks exist for unknown states.
- [ ] Consumers understand polling/callbacks, partial results, and retry semantics.
- [ ] Owners are accountable for deployments, incidents, and versions.

## 35. Key Takeaways

Designing APIs around business behavior and responsibilities means **designing contracts of capabilities and outcomes**, not merely naming endpoints. Start from use cases, bounded contexts, owners, and invariants; let the owning service decide state transitions, expose appropriate commands/queries/events, and hide internal data structures.

A strong API tells consumers **what to ask for, when an action is allowed, what outcome has definitely occurred, and what to do on error or timeout**. That is the foundation enabling teams to change and deploy independently while preserving correctness, observability, and reliability across the entire system.