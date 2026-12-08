# Proposing Bounded Contexts and a Context Map for Ordering, Inventory, and Payment

An ordering process typically spans multiple business capabilities: order intake, checking and reserving stock, payment authorization, and order confirmation. If everything is lumped into a single large Order model, that model would have to understand how stock quantities are managed, payment transaction lifecycles, and ordering policies. If split mechanically by tables or services, the new boundaries might merely replicate the dependencies of the old system.

Domain-Driven Design (DDD) helps find boundaries based on language, responsibilities, and business invariants. This practice exercise proposes three Bounded Contexts: Ordering, Inventory, and Payment; describes the Context Map between them; identifies Aggregates, Value Objects, Repositories, and Domain Events; and then combines them into an ordering flow that can recover when a step fails.

This is a reference model for an online sales system. Specific policies—such as reservation expiration duration, capture timing, whether backorders are allowed, or partial delivery handling—must be confirmed with domain experts before implementation.

## 1. Problem Statement and Scope

A customer places an order containing one or more products. The system needs to:

1. Intake order details and lock prices at placement time.
2. Check and reserve sufficient stock quantities.
3. Request the payment provider to authorize the required amount.
4. Confirm the order once business conditions are satisfied.
5. Handle stock rejections, payment declines, timeouts, or a temporarily unavailable system.

Each capability has its own data and rules. For example:

- Ordering decides whether an order is valid to place, what status the order is in, and which terms the customer accepted.
- Inventory decides which quantities can be reserved, which reservations are still valid, and whether they can be released.
- Payment decides whether an authorization/payment request is valid, has been processed, or was declined.

The goal is to propose boundaries that protect those rules and contracts to coordinate between them.

### 1.1. Working Assumptions

For consistency across the example, this practice uses the following assumptions:

- An order is confirmed when inventory has reserved sufficient stock and payment is authorized.
- Each stock reservation request has a stable reservation ID.
- Each payment request has a stable payment request ID/idempotency key.
- The workflow can complete asynchronously; a pending state is shown to the user.
- Each Bounded Context owns its data and invariants.
- Contexts communicate via command/API and event contracts, without writing directly to each other's databases.

These are assumptions for the exercise, not universal rules. Some businesses capture funds after delivery, allow partial fulfillment, or allow pre-orders when stock is unavailable. Those choices change states and workflows without breaking the principle of clear ownership.

## 2. Discovering Language and Business Responsibilities

Before naming services, clarify terms with domain experts:

| Term | Meaning in the example | Questions to confirm |
|---|---|---|
| Order | Purchase commitment created by a customer | When is an order considered placed? |
| Order Line | A product item and quantity the customer wants to buy | Can the same SKU appear on multiple lines? |
| Unit Price Snapshot | Locked price for a line item | Is price locked at add-to-cart or at order placement? |
| Reservation | Quantity held for an order | How long is stock reserved? |
| Available Quantity | Quantity available to allocate | Does it exclude damaged goods, stock under audit, and expired reservations? |
| Payment Authorization | Confirmation of payment capability/hold on funds | When is capture/collection performed? |
| Payment Capture | Recording funds actually collected | Can capture happen multiple times or partially? |
| Order Confirmation | Order satisfies confirmation conditions | Are additional delivery or fraud checks required? |

Closely related terms must be distinguished. “Reserving stock” does not mean stock has left the warehouse. “Payment authorization” does not necessarily mean funds have been collected. “Placing an order” is also not synonymous with “confirming an order” if the process must wait for inventory and payment.

### 2.1. Identifying Invariants of Each Capability

An invariant is a condition that must always hold true within the consistency boundary a model can protect.

| Capability | Candidate Invariants |
|---|---|
| Ordering | Order must have at least one valid line when placed; confirmed order cannot modify line items; total and currency are consistent |
| Inventory | Do not reserve beyond allocatable quantity; one reservation ID must not create two reservations; only valid reservations can be released |
| Payment | One payment request ID must not create two authorizations; amount and currency must match the request; transactions only transition along valid states |

Each invariant must have a responsible context. Ordering should not directly update stock counts or set Payment transaction states just to “keep data in sync”.

## 3. Proposing Three Bounded Contexts

### 3.1. Ordering Context

**Goal:** manage purchase intent and order lifecycle.

Ordering owns:

- Order and Order Line.
- Prices, taxes, discounts, or fees locked per order policy.
- Business status of the order.
- References to customer, SKU, reservation, and payment.
- Decisions to confirm, reject, or cancel orders according to conditions Ordering is responsible for.

Ordering does not own:

- Physical counts, available quantities, and warehouse reservations.
- Actual payment transaction states.
- Integration details with payment providers.

Ordering can store `ReservationId` and `PaymentId` as references. Holding a reference does not grant Ordering permission to mutate Aggregates belonging to other contexts.

### 3.2. Inventory Context

**Goal:** protect stock accuracy and allocation.

Inventory owns:

- Stock Item by SKU, warehouse, or location.
- On-hand, reserved, and allocatable quantities.
- Reservations and reservation expiration windows.
- Rules for reserving, releasing, committing shipment outbound, and stock adjustments.

Inventory does not need to know the full Order structure, customer policies, or discount calculations. It receives reservation requests with SKU, quantity, and necessary business references.

### 3.3. Payment Context

**Goal:** manage payment transaction lifecycles.

Payment owns:

- Payment Intent/Transaction.
- Authorization, capture, void, and refund.
- Idempotency keys and provider references.
- Transaction status, amount, currency, and history.
- Mapping payment gateway errors into meaningful Payment outcomes.

Payment does not own Order status. It can emit `PaymentAuthorized` or `PaymentDeclined`; Ordering decides order status based on that outcome and the remaining conditions.

### 3.4. Ownership Table

| Concept | Owning Context | What can other contexts do? |
|---|---|---|
| Order | Ordering | Send commands or consume events about order outcomes |
| Order Line | Ordering | Reference SKU and locked price data |
| Stock Item | Inventory | Send reserve/release requests; read published information |
| Reservation | Inventory | Store `ReservationId` for tracking |
| Payment Intent | Payment | Send authorize/capture/void/refund requests |
| Payment Transaction | Payment | Store `PaymentId` and handle outcome events |
| Order Summary projection | Read Model/Reporting | Read for display, never use as source of truth for invariants |

## 4. Context Map and Relationships Between Contexts

In this proposal, Inventory and Payment are upstream suppliers to Ordering for the data/service contracts they provide. Ordering is the downstream customer because it depends on reservation and payment outcomes to complete the order.

The Context Map must distinguish two directions:

- **Supplier contract/event:** data and outcomes published by upstream contexts to downstream.
- **Command/API request:** commands sent by Ordering to Inventory or Payment to request actions.

The two directions can point opposite ways in the same relationship. Upstream/downstream describes model and contract influence, not that every message flows one way.

~~~mermaid
flowchart LR
    I[Inventory Context<br/>Upstream Supplier]
    P[Payment Context<br/>Upstream Supplier]
    O[Ordering Context<br/>Downstream Customer]
    R[Reporting / Read Model]

    I -->|Published Language:<br/>InventoryReserved / Rejected| O
    P -->|Published Language:<br/>PaymentAuthorized / Declined| O
    O -->|Order events| R
    I -->|Inventory events| R
    P -->|Payment events| R

    O -.->|Reserve / Release command| I
    O -.->|Authorize / Void command| P
~~~

Solid arrows represent event/data publication directions in the diagram; dashed arrows represent commands from Ordering to providers. When drawing a Context Map for a real organization, also record team ownership, contract changeability, and coordination levels across teams.

### 4.1. Customer–Supplier

Ordering relies on Inventory and Payment to deliver outcomes with stable contracts. If teams align roadmaps and agree on contract changes, a Customer–Supplier relationship can fit well.

The Supplier needs to:

- Publish semantics of commands/events.
- Manage versioning and backward compatibility.
- Announce breaking contract changes.
- Provide SLAs and error policies.

The Customer needs to:

- Clearly state needed data and behaviors.
- Not depend on the supplier's internal schema.
- Have contract tests and version handling.
- Not assume responses always arrive instantaneously.

### 4.2. Open Host Service and Published Language

Inventory can expose a standard API/command endpoint to reserve stock; Payment exposes an API to authorize. Events are published using a Published Language such as `InventoryReserved` and `PaymentAuthorized`.

Published Language is an integration contract, not the entire internal domain model. Events should not contain ORM entities or internal Aggregate object graphs.

### 4.3. Anti-Corruption Layer

If Payment integrates with an external provider or Inventory still lives inside a legacy system, an ACL sits at that boundary to translate provider/legacy models into internal models.

Ordering can also have an ACL if it consumes legacy contracts. When the three new contexts communicate through contracts designed for one another, every relationship does not necessarily require a full ACL; a small adapter/translator can suffice. An ACL is especially valuable when an upstream model has different semantics or is outside the team's control.

### 4.4. Reporting Is a Consumer, Not an Owner

Reporting can subscribe to events from all three contexts to build Order Summary, revenue, or fulfillment status views. Read models can lag and be rebuilt. They must never be used to decide stock reservations or confirm payments.

## 5. Tactical Design: Aggregates and Value Objects

Aggregates are chosen by the invariants they must protect, not by object relationships or the desire to lump all data into one graph.

### 5.1. Ordering Aggregate

Aggregate Root: `Order`.

Components may include:

- `OrderId`
- `CustomerId`
- `OrderLine` (SKU, quantity, unit price snapshot)
- `Money` (subtotal, discount, tax, total)
- `OrderStatus`
- `ReservationId` and `PaymentId` once corresponding results arrive

Invariants:

- Only draft orders can modify order lines.
- An empty order cannot be placed.
- Every order line must have a valid quantity and prices in the same currency.
- Upon placing an order, prices and policies are locked per the defined business moment.
- Confirm only when both stock and payment conditions are satisfied.

Do not place stock item lists or full payment transactions inside the Order Aggregate. They belong to Aggregates in other contexts.

### 5.2. Inventory Aggregate

Candidate Aggregate Root: `StockItem` by SKU and warehouse, or a separate `Reservation` Aggregate if scale and invariants require it.

Invariants:

- Available quantity is non-negative.
- Reserved quantity does not exceed allocatable quantity.
- The same reservation ID does not reserve stock twice.
- Only reservations in valid states can be released/committed.
- Concurrent operations must not oversell inventory.

If an order has multiple SKUs across multiple warehouses, Inventory can allocate according to policy and manage reservations at the use-case level. Do not lump the entire warehouse into one Aggregate just to have one giant transaction.

### 5.3. Payment Aggregate

Candidate Aggregate Root: `PaymentIntent` or `PaymentTransaction`.

Invariants:

- Payment request ID is unique within a defined scope.
- Amount and currency do not change arbitrarily after authorization.
- One intent must not be inadvertently authorized twice into multiple transactions.
- Capture does not exceed authorized amount per policy.
- Void/refund can only occur in permitted states.

The Payment Aggregate stores business state and provider references. Do not let Ordering call provider SDKs directly and update payment status itself.

### 5.4. Value Objects Used Across Contexts

| Value Object | Meaning |
|---|---|
| `Sku` | Product code per internal rules |
| `Quantity` | Meaningful count and unit |
| `Money` | Amount paired with currency and valid operations |
| `OrderId` | Order identifier |
| `ReservationId` | Reservation request identifier |
| `PaymentRequestId` | Payment/idempotency request identifier |
| `WarehouseId` | Warehouse identifier |
| `TimeWindow` | Duration for which a reservation remains valid |

Names and types may look similar across contexts, but sharing the same class/package is not mandatory. Each context can define Value Objects tailored to its semantics; integration contracts use stable data types translated at boundaries.

## 6. Repositories and Data Access Rights

Each Repository works with Aggregate Roots owned by its context:

| Repository | Context | Responsibility |
|---|---|---|
| `OrderRepository` | Ordering | Load/save `Order` |
| `StockItemRepository` | Inventory | Load/save `StockItem` |
| `ReservationRepository` | Inventory | Look up reservation by ID when reservation is a separate Aggregate |
| `PaymentIntentRepository` | Payment | Load/save `PaymentIntent` |

Do not create an `OrderRepository` with methods that directly update stock or Payment status. Do not let a repository transaction span three databases pretending all three Aggregates share one consistency boundary.

Screen queries can use a separate Query Service/read model. Repositories focus on Aggregates; read models optimize for the questions being answered.

## 7. Commands and Domain Events Between Contexts

A Command is a request to perform an action; an Event is a fact that has happened. Naming and contracts must distinguish these two.

| Receiving Context | Command | Resulting Event |
|---|---|---|
| Ordering | `PlaceOrder` | `OrderSubmitted` |
| Inventory | `ReserveInventory` | `InventoryReserved` or `InventoryReservationRejected` |
| Inventory | `ReleaseReservation` | `InventoryReleased` or `ReservationReleaseFailed` |
| Payment | `AuthorizePayment` | `PaymentAuthorized` or `PaymentDeclined` |
| Payment | `VoidAuthorization` | `PaymentAuthorizationVoided` |
| Ordering | `ConfirmOrder` | `OrderConfirmed` |
| Ordering | `RejectOrder` | `OrderRejected` |

Events should carry enough data for consumers to understand what happened without querying the producer's internal schema. Example:

~~~json
{
  "eventId": "evt-901",
  "eventType": "InventoryReserved",
  "schemaVersion": 1,
  "occurredAt": "2026-11-18T10:15:30Z",
  "correlationId": "checkout-781",
  "causationId": "cmd-reserve-55",
  "reservationId": "res-440",
  "orderId": "ord-1001",
  "warehouseId": "wh-01",
  "lines": [
    {"sku": "SKU-01", "quantity": 2}
  ],
  "expiresAt": "2026-11-18T10:30:30Z"
}
~~~

This payload is only an example. Timezone, precision, currency, units, schema compatibility, sensitive fields, and access controls must be defined before publishing contracts.

### 7.1. Correlation and Causation

`correlationId` links messages belonging to the same ordering workflow. `causationId` indicates which command/event triggered the current message. These IDs help trace a process across Ordering, Inventory, and Payment.

Do not rely solely on timestamps for ordering across contexts because clocks can skew. Use stream revision, sequence, or version per Aggregate when stale event detection is needed.

## 8. End-to-End Workflow: Saga Orchestrated by Ordering

Ordering across three contexts is a workflow of multiple local transactions. There is no single shared database transaction covering `Order`, `StockItem`, and `PaymentIntent`.

A Process Manager/Saga in Ordering can track the workflow:

1. Ordering receives `PlaceOrder`, validates the Order, and saves it with status `PENDING`.
2. Ordering emits `ReserveInventory`.
3. Inventory checks and reserves stock within Inventory's transaction.
4. Inventory emits `InventoryReserved` or `InventoryReservationRejected`.
5. If stock reservation succeeds, Ordering emits `AuthorizePayment`.
6. Payment performs authorization and emits `PaymentAuthorized` or `PaymentDeclined`.
7. When payment is authorized, Ordering confirms the order.
8. If payment is declined, Ordering asks Inventory to release the reservation and transitions the order to a failed/cancelled state per policy.

~~~mermaid
sequenceDiagram
    participant C as Customer
    participant O as Ordering / Saga
    participant I as Inventory
    participant P as Payment

    C->>O: PlaceOrder
    O->>O: Save Order PENDING
    O->>I: ReserveInventory
    I->>I: Check invariant and commit reservation
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment
    P->>P: Authorize and commit result
    P-->>O: PaymentAuthorized
    O->>O: ConfirmOrder
    O-->>C: OrderConfirmed
~~~

### 8.1. Stock Reservation Failure Branch

If Inventory rejects due to insufficient stock, Ordering does not send an authorization request. The Saga transitions the order to `REJECTED` or another pending status per backorder policy.

~~~mermaid
sequenceDiagram
    participant O as Ordering / Saga
    participant I as Inventory
    O->>I: ReserveInventory
    I-->>O: InventoryReservationRejected
    O->>O: RejectOrder
~~~

### 8.2. Payment Declined Branch

If stock was reserved but Payment declines authorization, Ordering must release the reservation. Releasing is a new command in Inventory, not a rollback of Inventory's committed transaction.

~~~mermaid
sequenceDiagram
    participant O as Ordering / Saga
    participant I as Inventory
    participant P as Payment
    O->>I: ReserveInventory
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment
    P-->>O: PaymentDeclined
    O->>I: ReleaseReservation
    I-->>O: InventoryReleased
    O->>O: Mark Order payment failed
~~~

If release fails, the saga needs a `COMPENSATION_PENDING` or `MANUAL_REVIEW` state, bounded retries, and operational alerts. Never mark cancellation complete while the reservation remains active without reflecting that reality.

### 8.3. Timeouts and Indeterminate Outcomes

A timeout does not prove the operation failed. Payment may have authorized but the response was lost. Ordering needs to resend the same `paymentRequestId` or query status by that ID. Never generate a new request ID on each retry, otherwise two authorizations could occur.

Similarly, reservation commands need a stable `reservationId`. Consumers must handle retries idempotently and return the prior outcome if the same request was already processed.

### 8.4. Orchestration vs. Choreography

In the example, Ordering orchestrates because the process has multiple steps, timeouts, and compensation. The Process Manager persists saga state and dispatches the next command based on received events.

Choreography can fit short, low-branch flows where contexts react directly to events. However, when a workflow has many failure branches and needs a central place to track progress, orchestration is usually easier to observe.

### 8.5. Example: Inventory Aggregate Reserving Stock

The following snippet illustrates how Inventory protects invariants at the Aggregate Root. Supporting types are condensed to focus on behavior:

~~~java
record ReservationId(String value) {}
record OrderId(String value) {}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}

enum ReservationStatus {
    ACTIVE, RELEASED, COMMITTED
}

record Reservation(
    ReservationId id,
    OrderId orderId,
    Quantity quantity,
    ReservationStatus status
) {
    boolean matches(OrderId order, Quantity requested) {
        return orderId.equals(order) && quantity.equals(requested);
    }
}

record InventoryReserved(
    ReservationId reservationId,
    OrderId orderId,
    Quantity quantity
) {}

final class StockItem {
    private final Sku sku;
    private int onHand;
    private int reserved;
    private final Map<ReservationId, Reservation> reservations =
        new HashMap<>();

    InventoryReserved reserve(
            ReservationId reservationId,
            OrderId orderId,
            Quantity quantity) {
        Reservation previous = reservations.get(reservationId);
        if (previous != null) {
            if (!previous.matches(orderId, quantity)) {
                throw new IdempotencyKeyConflict();
            }
            if (previous.status() != ReservationStatus.ACTIVE) {
                throw new ReservationAlreadyFinalized();
            }
            return new InventoryReserved(reservationId, orderId, quantity);
        }

        int available = onHand - reserved;
        if (quantity.value() > available) {
            throw new InsufficientStock(sku);
        }

        reserved += quantity.value();
        reservations.put(
            reservationId,
            new Reservation(
                reservationId, orderId, quantity, ReservationStatus.ACTIVE
            )
        );
        return new InventoryReserved(reservationId, orderId, quantity);
    }
}
~~~

This is illustrative code; constructors, getters, release/commit methods, and domain-specific error types should be added per actual domain rules. In a real application, checking revision and saving `StockItem` must happen atomically using optimistic locking or suitable concurrency controls. Events are published only after transaction commit, typically via an outbox.

The example also shows that idempotency must check the request contents too. If the same reservation ID has a different order or quantity, that is an idempotency key conflict and must not return a fake success result.

### 8.6. Example: Coordinating Process Manager

The Process Manager stores saga progress and dispatches subsequent commands. Pseudocode:

~~~java
final class OrderProcessManager {
    private final SagaRepository sagas;
    private final CommandOutbox commands;

    void on(OrderSubmitted event) {
        sagas.startIfAbsent(
            event.orderId(),
            event.correlationId(),
            SagaStage.WAITING_FOR_INVENTORY
        );
        commands.enqueueOnce(
            "reserve-" + event.orderId(),
            new ReserveInventory(
                event.orderId(),
                event.reservationId(),
                event.lines()
            )
        );
    }

    void on(InventoryReserved event) {
        OrderSaga saga = sagas.load(event.orderId());
        if (!saga.isWaitingForInventory()) {
            return;
        }
        saga.recordReservation(event.reservationId());
        saga.moveTo(SagaStage.WAITING_FOR_PAYMENT);
        sagas.save(saga);
        commands.enqueueOnce(
            "authorize-" + event.orderId(),
            new AuthorizePayment(
                event.orderId(),
                saga.paymentRequestId(),
                saga.amount()
            )
        );
    }

    void on(PaymentAuthorized event) {
        OrderSaga saga = sagas.load(event.orderId());
        if (!saga.isWaitingForPayment()) {
            return;
        }
        saga.recordPayment(event.paymentId());
        saga.moveTo(SagaStage.CONFIRMING_ORDER);
        sagas.save(saga);
        commands.enqueueOnce(
            "confirm-" + event.orderId(),
            new ConfirmOrder(event.orderId(), event.paymentId())
        );
    }

    void on(PaymentDeclined event) {
        OrderSaga saga = sagas.load(event.orderId());
        if (!saga.canCompensateReservation()) {
            return;
        }
        saga.moveTo(SagaStage.RELEASING_INVENTORY);
        sagas.save(saga);
        commands.enqueueOnce(
            "release-" + event.orderId(),
            new ReleaseReservation(event.orderId(), saga.reservationId())
        );
    }
}
~~~

The pseudocode omits handlers for timeouts, reservation release results, payment voiding, retries, and manual review. In implementation, updating saga state and writing commands to the outbox must occur in the same transaction. Consumers need Inbox/deduplication by event ID; command IDs must be stable so retries do not create duplicate side effects.

There is no need to store the entire saga state inside the `Order` Aggregate. `Order` owns order lifecycle; the Process Manager owns multi-context coordination progress. The two states are related but serve different purposes and lifecycles.

## 9. Consistency Boundaries and Eventual Consistency

Each context has local transactions protecting its invariants:

- Ordering transaction updates `Order` and saga state.
- Inventory transaction updates `StockItem`/`Reservation`.
- Payment transaction updates `PaymentIntent`/`Transaction`.

Contexts converge through events and commands. Therefore, users may see an order in `PENDING` while Inventory or Payment is processing. This is a valid intermediate state if modeled and communicated clearly.

### 9.1. Do Not Use Read Models to Protect Invariants

Read models can lag. Ordering should not look at an inventory dashboard and decide on its own that stock is sufficient; Inventory must re-verify within its own transaction. Similarly, an Order Summary cannot prove payment has been authorized.

### 9.2. Transactional Outbox

If Ordering saves `Order` and then publishes `OrderSubmitted` separately, those two independent operations can diverge. Transactional Outbox writes Aggregate changes and the outbox message in the same transaction. A publisher dispatches messages after commit and retries as needed.

Consumers use Inbox/deduplication or idempotent handlers to avoid duplicate processing. Monitor outbox backlog, message age, and dead-letter queues.

### 9.3. Do Not Default to Distributed Transactions

Distributed transactions can fit environments with supporting resource managers and true atomicity requirements. However, external payment provider APIs or standalone inventory systems typically do not participate in a shared transaction. A Saga with local transactions, intermediate states, and compensation is usually more practical.

## 10. Read Models for User Experience

Ordering can provide a query model for the order detail page:

| Field | Source |
|---|---|
| Order ID, line items, total | Ordering |
| Order status | Ordering |
| Reservation status/expiry | Events from Inventory |
| Payment status | Events from Payment |
| Last updated/version | Projection processor |

The read model can aggregate events from all three contexts to display progress. It is not allowed to write back to source Aggregates. If projections lag, the UI can display “Processing” along with the last updated timestamp.

For read-your-writes requirements, Ordering can return the `PENDING` state immediately after the command. The UI does not have to wait for every projection to complete before responding.

## 11. Conceptual API and Contract Design

Command APIs should reflect intent rather than exposing table structures:

~~~http
POST /orders
Idempotency-Key: checkout-781
Content-Type: application/json

{
  "customerId": "cus-17",
  "currency": "VND",
  "lines": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
~~~

The initial response might be:

~~~json
{
  "orderId": "ord-1001",
  "status": "PENDING",
  "message": "Order is being processed"
}
~~~

This API should not pretend the order is confirmed if the saga has not finished. A query endpoint can be provided:

~~~http
GET /orders/ord-1001
~~~

Internal APIs:

- Inventory: `POST /reservations`, `POST /reservations/{id}/release`, `GET /reservations/{id}`.
- Payment: `POST /payment-authorizations`, `POST /payment-authorizations/{id}/void`, `GET /payment-intents/{id}`.

These are contract design examples, not a mandate to use REST. Message commands/events are equally suitable for asynchronous use cases.

## 12. Module Structure and Deployment

A Bounded Context is a model and language boundary; it does not automatically mandate a microservice. You can deploy multiple contexts inside a modular monolith early on, provided ownership is maintained and contexts do not directly access each other's internal data.

An illustrative module structure:

~~~text
ordering/
  domain/
    Order
    OrderLine
    Money
    OrderPolicy
    OrderSubmitted
  application/
    PlaceOrderHandler
    OrderProcessManager
    InventoryPort
    PaymentPort
  infrastructure/
    OrderRepositoryAdapter
    OutboxPublisher
  api/
    OrderController

inventory/
  domain/
    StockItem
    Reservation
    Quantity
    InventoryReserved
  application/
    ReserveInventoryHandler
    ReleaseReservationHandler
  infrastructure/
    StockRepositoryAdapter

payment/
  domain/
    PaymentIntent
    PaymentTransaction
    Money
    PaymentAuthorized
  application/
    AuthorizePaymentHandler
    VoidAuthorizationHandler
  infrastructure/
    PaymentProviderAdapter
~~~

Modules can live in the same repository without sharing Aggregates or accessing each other's tables. Contracts between contexts should be explicitly published, versioned, and tested.

### 12.1. When to Split Deployments?

Split into independent services only when operational or organizational reasons are clear:

- Different scaling needs.
- Different security/compliance requirements.
- Independent owning teams and release cadences.
- Valuable failure isolation.
- Sufficiently stable integration contracts.

If split too early, the costs of networking, retries, observability, deployment, and consistency can outweigh the benefits. Keeping a modular monolith with clear boundaries can be a sound first step.

## 13. Testing Strategy for the Entire Design

Testing should progress from local rules to cross-context workflows.

| Test Level | Context/Scope | Example |
|---|---|---|
| Unit test | Ordering | Cannot place empty order; prices and total consistent |
| Unit test | Inventory | Cannot over-reserve stock; reservation ID idempotent |
| Unit test | Payment | No duplicate authorization; valid currency and amount |
| Application test | Ordering saga | Sends `ReserveInventory` before `AuthorizePayment` |
| Contract test | Inventory/Payment | Schema, version, error mapping |
| Integration test | Each context | Repository, transaction, outbox/inbox |
| Saga test | Overall flow | Releases reservation when payment is declined |
| Concurrency test | Inventory/Payment | Two concurrent commands do not violate invariants |
| End-to-end | Full journey | Placing order through `OrderConfirmed` |

### 13.1. Success Scenario

- Customer submits a valid order.
- Inventory reserves sufficient quantities.
- Payment authorizes successfully.
- Ordering confirms the order.
- Read model displays the final state.

### 13.2. Failure Scenarios

- Insufficient stock.
- Payment declined.
- Payment timeout when authorization actually succeeded.
- Reservation expires before payment completes.
- Duplicate event delivery.
- Out-of-order event delivery.
- Consumer crashes after processing data but before checkpointing.
- Compensation release reservation fails.

Tests must verify not only the final outcome but also intermediate states and recoverability.

## 14. Decisions to Clarify with Domain Experts

Before turning the proposal into a production design, answer:

1. When is an Order considered placed, confirmed, and fulfilled?
2. Are multi-warehouse orders or partial shipments allowed?
3. How long does a reservation last and who renews it?
4. If a reservation expires while Payment is authorizing, how should it be handled?
5. Does Payment only authorize or capture immediately? When does capture happen?
6. When Payment times out, is there a status query API by idempotency key?
7. If Payment is authorized but Order cannot confirm, is it voided automatically?
8. Are backorders or pre-orders allowed when out of stock?
9. Are there quantity limits per customer, SKU, or campaign?
10. Where are currency, taxes, shipping fees, and rounding finalized?
11. Who has authority to cancel an order after confirmation or dispatch?
12. What is the maximum acceptable lag for Reporting?

These questions directly impact Aggregate Boundaries, states, event contracts, and Sagas. Do not hardcode answers in code before the business confirms them.

## 15. Common Wrong Choices

- **One Order Aggregate containing both stock and payment:** creates an artificial consistency boundary with multiple owners.
- **One shared database where every context writes freely:** destroys clear data ownership.
- **Splitting microservices by table:** technical boundaries fail to reflect invariants and language.
- **Ordering deciding stock availability itself:** uses stale data or lacks concurrency control to protect stock.
- **Ordering directly updating Payment status:** violates transaction ownership.
- **Calling Payment before saving Order without idempotency:** timeouts can create duplicate transactions or orphaned records.
- **Treating authorize as capture:** confuses holding funds with actual fund collection.
- **No PENDING state:** UI reports success before the process finishes.
- **No Saga/process state:** hard to recover when intermediate steps fail.
- **Treating compensation as rollback:** committed reservations/payments do not vanish on their own.
- **No outbox/inbox:** events can be lost or cause duplicate effects.
- **Using a read model to decide stock reservations:** projections can lag.
- **Event contracts exposing ORM models:** consumers depend on internal implementation.
- **Not defining upstream/downstream:** unclear who owns contract versioning and compatibility.

## 16. Proposed Implementation Roadmap

A safe roadmap might include:

1. **Discovery:** Event Storming the ordering flow, identifying terms, actors, commands, events, and exceptions.
2. **Context mapping:** finalizing Ordering, Inventory, Payment responsibilities and supplier/customer relationships.
3. **Domain modeling:** designing Aggregates, Value Objects, invariants, and Domain Events per context.
4. **Contract design:** defining commands/events, IDs, versions, idempotency, errors, and timeouts.
5. **Local implementation:** implementing each context and Repository inside a modular monolith or appropriate services.
6. **Process orchestration:** building the saga/process manager and compensation.
7. **Consistency plumbing:** transactional outbox, inbox, retries, dead-lettering, and reconciliation.
8. **Read model:** building the Order Summary projection and monitoring checkpoints.
9. **Testing:** unit, contract, integration, concurrency, saga, and end-to-end tests.
10. **Operational readiness:** metrics, tracing, alerts, runbooks, and failure drills.
11. **Incremental rollout:** canary by cohort, observe, and expand once criteria are met.

~~~mermaid
flowchart TD
    A[Event Storming and Ubiquitous Language] --> B[Bounded Contexts and Context Map]
    B --> C[Aggregates / Value Objects / Invariants]
    C --> D[Command and Event Contracts]
    D --> E[Ordering / Inventory / Payment]
    E --> F[Saga + Outbox / Inbox]
    F --> G[Read Model + Observability]
    G --> H[Contract / Integration / E2E tests]
    H --> I[Canary and Operations]
~~~

## 17. Design Checklist

- [ ] Ordering, Inventory, and Payment have distinct responsibilities and languages.
- [ ] Every invariant has a clear owning context.
- [ ] Context Map distinguishes upstream/downstream and command/event directions.
- [ ] Customer–Supplier and Published Language relationships have concrete contracts.
- [ ] Aggregate Boundaries are based on invariants, not object graphs.
- [ ] Repositories only access Aggregates belonging to their context.
- [ ] Value Objects meaningfully represent money, quantity, IDs, and time windows.
- [ ] Domain Events describe facts that have occurred.
- [ ] Commands and events are clearly distinguished.
- [ ] Saga includes intermediate states, timeouts, and compensation.
- [ ] Each context uses local transactions to protect its invariants.
- [ ] Outbox/inbox or equivalent mechanism handles messages safely.
- [ ] Stable idempotency keys exist for reservation and payment requests.
- [ ] Read models are never used instead of authoritative sources.
- [ ] Contracts are versioned and handle unknowns/errors.
- [ ] Tests cover success, failure, timeout, duplicates, out-of-order delivery, and concurrency.
- [ ] Observability, reconciliation, and operational runbooks exist.
- [ ] Unclear policies are confirmed with experts prior to production.

## 18. Practice Exercises

Use the proposed model to complete a concrete design:

1. Draw a Context Map for Ordering, Inventory, Payment, and Reporting.
2. Mark upstream/downstream, command directions, and event directions.
3. Write three invariants for each context.
4. Choose one Aggregate Root and at least three Value Objects for each context.
5. Define command/event contracts for the ordering flow.
6. Diagram a successful Saga and two failure branches.
7. Describe a Payment timeout with an indeterminate outcome.
8. Propose outbox/inbox structures and idempotency keys.
9. Define the read model for the order detail page.
10. Write test cases for quantity boundaries, currency, reservation expiry, and duplicate commands.

## 19. Self-Check Questions

1. Why should Ordering, Inventory, and Payment have separate models and ownership?
2. How does a Context Map differ from a microservice diagram?
3. How does upstream/downstream differ from command direction?
4. Why does Ordering store only `ReservationId`/`PaymentId` instead of owning other contexts' Aggregates?
5. What invariants need to be protected in Inventory and Payment?
6. Why is authorize not synonymous with capture?
7. How does a Saga coordinate the happy path and compensation when Payment is declined?
8. How do timeouts create indeterminate states, and how does idempotency help?
9. Why does each context need its own local transaction?
10. What risks do outbox/inbox solve when publishing/consuming events?
11. When should you use a modular monolith before splitting microservices?
12. Read models aggregating three contexts can lag; how does that affect business decisions?
13. Which policies require domain expert confirmation before deployment?

## Conclusion

The proposal for this problem consists of three Bounded Contexts with separate ownership: Ordering manages orders and confirmation decisions; Inventory protects stock and reservations; Payment manages authorization, capture, void, and refund. The Context Map shows that Inventory and Payment supply contracts to Ordering; Ordering sends commands and receives outcomes via events. Reporting only aggregates data for querying.

Aggregates and Repositories uphold invariants within each context. The Saga coordinates local transactions via commands/events, while outbox, inbox, idempotency, timeouts, and compensation allow the process to recover from errors. You can start with a modular monolith featuring clear module boundaries before splitting deployments. Finalize the design only after domain experts confirm open policies such as reservation expiry, payment capture, backorders, and partial fulfillment.
