# Illustrative Flow of Ordering, Payment, and Shipping in Microservices Architecture

## 1. Problem Statement and Objectives

Imagine an e-commerce system: a customer selects products, places an order, pays, and waits for a carrier to deliver it. On the UI, the user sees one continuous journey; behind the scenes, multiple services may handle independent parts of the work.

This lesson uses **one sample order** to explain how Microservices coordinate, how states are updated, and how the system handles failures when operations cannot sit inside a single database transaction. This is an illustrative flow for learning architecture—not a rigid prescription that every e-commerce system must have the same ordering or number of services.

After this lesson, you will be able to:

- Point out the responsibilities of Order, Inventory, Payment, and Shipping services.
- Trace an order from when the customer clicks "Place Order" until delivery.
- Distinguish commands requesting work to be done from events announcing facts that have occurred.
- Explain why eventual consistency, compensating transactions, duplicate handling, and observability are required.
- Sketch the happy path as well as several common failure flows yourself.

## 2. Context: A Concrete Order

Suppose a customer orders **2 items** from a store. The system generates order ID **`ORD-1001`**, with a total payable amount of **500,000 VND**. Inventory has stock, the payment gateway confirms the transaction, and the shipping carrier accepts shipment creation.

Core concepts:

| Component | Primary Responsibility | Data Owned by the Component |
| --- | --- | --- |
| API Gateway/BFF | Receive requests from web/mobile, authenticate, and route | Does not own business state of the order |
| Order Service | Create orders, store line items, totals, coordinate or track progress | Orders, order status, state transition history |
| Inventory Service | Check and reserve sellable stock quantities ahead of fulfillment | Available quantity, reserved quantity, reservation IDs |
| Payment Service | Integrate with payment providers, record charges/refunds | Payment transactions, status, gateway references |
| Shipping Service | Book shipping, generate tracking codes, track delivery | Shipments, tracking codes, delivery status |
| Notification Service | Send email, SMS, or in-app notifications | Notification jobs and delivery outcomes |
| Message broker | Deliver asynchronous events/commands between services | Messages and delivery metadata; does not replace business databases |

In this example, **Order Service or a Saga Orchestrator component** drives the workflow. Each service has a database under its own ownership. Order Service does not directly update inventory tables or payment transaction tables in another service's database.

**Key distinction:** "Order placed" means the request was accepted and persisted as an order; "Paid" means a valid financial outcome exists; "Shipment created" only means the carrier accepted the shipment for processing; "Delivered" requires a confirmed delivery signal. Never conflate these milestones.

## 3. End-to-End Happy Path

~~~mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant A as API Gateway
    participant O as Order Service / Saga
    participant I as Inventory Service
    participant P as Payment Service
    participant G as Payment Gateway
    participant S as Shipping Service
    participant N as Notification Service

    C->>A: POST /orders (cart, address, idempotencyKey)
    A->>O: Request order creation
    O->>O: Save ORD-1001, status PENDING
    O-->>C: 202 Accepted + orderId
    O->>I: ReserveStock(ORD-1001, 2 items)
    I-->>O: StockReserved(reservationId)
    O->>P: ChargePayment(ORD-1001, 500000 VND)
    P->>G: Create/confirm transaction
    G-->>P: Payment succeeded
    P-->>O: PaymentSucceeded(paymentId)
    O->>S: CreateShipment(ORD-1001, address)
    S-->>O: ShipmentCreated(trackingCode)
    O->>O: Status FULFILLING
    O->>N: Notify order confirmation
    N-->>C: Email / notification
    S-->>O: ShipmentDelivered(trackingCode)
    O->>O: Status DELIVERED
    O->>N: Notify delivered
~~~

The diagram emphasizes **causal relationships**; arrows do not imply every call is synchronous HTTP. In an asynchronous implementation, `ReserveStock`, `StockReserved`, `PaymentSucceeded`, and `ShipmentCreated` can travel through a broker. Some integrations with external partners still require HTTP or webhooks.

In this example, the system **reserves stock first, captures payment second, and creates the shipment after payment**. Another business might only authorize payment at checkout and capture funds upon warehouse dispatch. Choose the order according to the real system's sales, inventory, and refund rules.

## 4. Walking Step-by-Step Through `ORD-1001`'s Journey

### Step 1 — Receiving the Request and Creating the Order

The customer submits the cart, shipping address, and a duplicate-prevention key. The gateway authenticates and forwards the request to Order Service. Order Service performs basic validation, retrieves authoritative prices and promotions, computes the total, and creates the order in **`PENDING`** status.

Abbreviated example request:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-7f21

{
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ],
  "shippingAddressId": "ADDR-08",
  "paymentMethodToken": "pm_token_demo"
}
~~~

A sensible response for background processing:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "orderId": "ORD-1001",
  "status": "PENDING",
  "statusUrl": "/orders/ORD-1001"
}
~~~

**`202 Accepted`** means the workflow was accepted for processing—not that payment or delivery has been confirmed. An alternative design may return **`201 Created`** when the order resource is created immediately; what matters is that API documentation accurately describes the actual state.

Prices, promotions, and shipping fees must be computed or verified server-side. Never trust totals sent by a browser; a payment token is not a raw card number.

### Step 2 — Reserving Stock, Not Just "Checking Availability"

Order issues **`ReserveStock`** with the order ID, line items, and a unique request ID. Inventory Service executes a local transaction: it checks sellable stock, deducts available quantity or increments reserved quantity, and persists a **`reservationId`**.

Success result: **`StockReserved`**. If stock is insufficient: **`StockReservationRejected`**, and the Saga terminates along the failure branch without collecting payment.

Why "reserve" stock? Two customers might both see 1 unit remaining of the same product. If both only called a check-availability API before ordering, both could believe their purchase succeeded. The reservation decision must execute **atomically inside Inventory Service** using a mechanism appropriate to its data store (such as conditional updates, transaction locks, or version control).

Reservations should carry a TTL and expiration rules. If payment takes too long, reserved stock can be released by a controlled background job. Never expire a reservation that is actively transitioning to completion without checking its current state.

### Step 3 — Payment

Upon **`StockReserved`**, the Saga issues **`ChargePayment`**. Payment Service records a payment attempt, passes an idempotency key when calling the payment provider, and stores the mapping between **`orderId`**, **`paymentId`**, and the external transaction reference.

If the payment gateway returns success, Payment Service publishes **`PaymentSucceeded`**. If declined, it publishes **`PaymentFailed`** with an appropriate business error code; Order requests releasing the reserved inventory.

Sometimes the payment gateway responds slowly or drops the connection. **A timeout does not mean payment failed**: the transaction may have succeeded at the provider while the response was lost. Payment Service must query or reconcile transaction status before initiating a new charge or deciding to refund.

Never log or store sensitive raw card data in logs, events, or Order Service's database. Pass only the token/reference needed for each service's scope of responsibility.

### Step 4 — Creating the Shipment and Delivering

After **`PaymentSucceeded`**, the Saga requests **`CreateShipment`**. Shipping Service validates shipping details, calls the carrier system (if applicable), persists a shipment record, and emits **`ShipmentCreated`** with a **`trackingCode`**.

At this point, the order can move to **`FULFILLING`** or **`READY_TO_SHIP`**, depending on the system's status vocabulary. It is **not yet `DELIVERED`**. Subsequent events such as `ShipmentPickedUp`, `ShipmentInTransit`, and `ShipmentDelivered` arrive from the logistics system or verified webhooks.

When Shipping Service receives **`ShipmentDelivered`**, Order Service updates status to **`DELIVERED`** if that transition is valid. Notification Service can send a notification; a notification delivery failure must never automatically undo a delivered order.

### Step 5 — Customer Checking Progress

The frontend calls **`GET /orders/ORD-1001`** or receives updates via WebSocket/SSE/polling. The API returns statuses the system has **confirmed**, such as:

~~~json
{
  "orderId": "ORD-1001",
  "paymentStatus": "SUCCEEDED",
  "inventoryStatus": "RESERVED",
  "fulfillmentStatus": "IN_TRANSIT",
  "trackingCode": "TRK-12345",
  "orderStatus": "FULFILLING"
}
~~~

Never return `DELIVERED` merely because a `trackingCode` exists. The UI should clearly express "Processing payment," "Preparing order," "In transit," or "Delivered," avoiding a single generic "Success" label for distinct milestones.

## 5. Commands, Events, and Data Ownership

A **Command** expresses intent for a component to perform work, typically phrased in the imperative: **`ReserveStock`**, **`ChargePayment`**, **`CreateShipment`**, **`ReleaseStock`**, **`RefundPayment`**. A command can be rejected or fail.

An **Event** announces a fact that already occurred within a bounded context, typically phrased in the past tense: **`OrderPlaced`**, **`StockReserved`**, **`PaymentSucceeded`**, **`ShipmentCreated`**, **`ShipmentDelivered`**. The publishing service is responsible for ensuring the fact is true according to the data it owns.

Example table:

| Signal | Emitter | Receiver | Meaning |
| --- | --- | --- | --- |
| `OrderPlaced` | Order | Saga, Analytics | Order `ORD-1001` has been persisted |
| `ReserveStock` | Saga | Inventory | Attempt to reserve 2 items |
| `StockReserved` | Inventory | Saga | Stock reservation succeeded |
| `ChargePayment` | Saga | Payment | Execute/verify the payment |
| `PaymentSucceeded` | Payment | Saga, Order | Payment was confirmed |
| `CreateShipment` | Saga | Shipping | Create shipment for the order |
| `ShipmentCreated` | Shipping | Saga, Order | Shipment record and tracking code created |
| `ShipmentDelivered` | Shipping | Order, Notification | Shipment delivery confirmed |

In orchestration, the Saga knows which step comes next; business services do not need to know the entire workflow. In choreography, each service reacts directly to the preceding service's events. Both can work well, though **workflows with complex compensation steps are often easier to observe when Saga progress is stored explicitly in one place**.

Events should carry enough metadata for routing and tracing:

~~~json
{
  "eventId": "evt-87aa",
  "eventType": "PaymentSucceeded",
  "eventVersion": 1,
  "occurredAt": "2026-11-11T10:00:00Z",
  "correlationId": "checkout-7f21",
  "causationId": "cmd-charge-09",
  "orderId": "ORD-1001",
  "paymentId": "PAY-9001",
  "amountMinor": 500000,
  "currency": "VND"
}
~~~

This sample payload does not represent a mandatory standard schema. **`eventId`** identifies the event for deduplication; **`correlationId`** links operations from a single checkout; **`causationId`** points to the direct trigger that produced the event. For VND, `amountMinor` here is an integer unit per the example system's convention; in real systems, currency unit normalization and rounding rules must be consistent across all parties.

Do not stuff full customer profiles or payment secrets into events, since many consumers may read those events.

## 6. Order State vs. Individual Service States

An illustrative state model:

| Order State | Meaning | Next Operation |
| --- | --- | --- |
| `PENDING` | Order received, awaiting stock reservation | `ReserveStock` |
| `STOCK_RESERVED` | Stock reserved, awaiting payment | `ChargePayment` |
| `PAID` | Payment succeeded, shipment not yet created | `CreateShipment` |
| `FULFILLING` | Shipment created, preparing/in transit | Monitor Shipping |
| `DELIVERED` | Carrier confirmed delivery | Complete fulfillment |
| `REJECTED` | Invalid order or out of stock before payment | Notify outcome |
| `COMPENSATING` | An earlier step succeeded but a later step failed; compensating | `RefundPayment`/`ReleaseStock` |
| `CANCELLED` | Cancellation confirmed per business rules | End cancellation flow |
| `MANUAL_REVIEW` | Requires exception handling/reconciliation | Staff or reconciliation job |

This is **Order's composite state**. Payment has its own states such as `INITIATED`, `SUCCEEDED`, `FAILED`, `REFUND_PENDING`, `REFUNDED`. Shipping has `CREATED`, `PICKED_UP`, `IN_TRANSIT`, `DELIVERED`, `DELIVERY_FAILED`. Do not force these states into one identical enum.

Every state update command must validate **legal state transitions**. For example, a duplicate `ShipmentCreated` arriving after `ShipmentDelivered` must not regress Order from `DELIVERED` back to `FULFILLING`. When events arrive out of order, use versions/sequences or transition rules based on the source state.

## 7. Failure Branches and Compensating Transactions (Saga)

In a monolith with one database, multiple operations can sit inside a single ACID transaction. When Order, Inventory, Payment, and Shipping own separate databases, the system **must not assume** it can roll back all steps with a single SQL command.

Saga splits the workflow into **local transactions**, and when a later step fails, issues **compensating actions** to handle the effects of completed steps. A compensating action is a new business operation, not turning back time: refunds can take time and may require reconciliation.

### Scenario A — Out of Stock Before Payment

1. Order creates the order in `PENDING`, sends `ReserveStock`.
2. Inventory emits `StockReservationRejected` due to insufficient quantity.
3. Saga transitions Order to `REJECTED` and notifies out-of-stock.
4. `ChargePayment` is never issued, so no charge needs refunding.

### Scenario B — Reservation Succeeded, Payment Declined

1. Inventory already emitted `StockReserved`.
2. Payment confirms `PaymentFailed` (e.g., provider declined).
3. Saga issues **`ReleaseStock`** with the held `reservationId`.
4. Inventory confirms `StockReleased`.
5. Order transitions to `CANCELLED`/`REJECTED` per policy; customer is notified.

If `ReleaseStock` times out, Saga stays in `COMPENSATING` and retries according to policy; never claim stock was returned without confirmation.

### Scenario C — Payment Captured, Shipment Creation Fails

1. `PaymentSucceeded` is confirmed; Order is `PAID`.
2. Shipping returns `ShipmentCreationFailed` because address/carrier is unavailable.
3. Policy may allow **switching carriers** or holding the order for manual handling. If cancellation is forced, Saga requests **`RefundPayment`** and then **`ReleaseStock`**.
4. Payment confirms `RefundSucceeded`; Inventory confirms `StockReleased`.
5. Order transitions to the appropriate terminal state only after required compensations complete. If the refund is still pending, remain in `COMPENSATING`/`REFUND_PENDING` instead of displaying "refunded."

The compensation flow when cancellation is forced can be represented as:

~~~mermaid
flowchart TD
    A[PaymentSucceeded] --> B[CreateShipment]
    B --> C{Shipment created?}
    C -->|Yes| D[FULFILLING]
    C -->|No| E{Alternative delivery available?}
    E -->|Yes| F[Try bounded alternative carrier]
    F --> C
    E -->|No| G[COMPENSATING]
    G --> H[RefundPayment]
    H --> I{RefundSucceeded?}
    I -->|No or uncertain| J[Safe retry / reconcile / manual handling]
    J --> H
    I -->|Yes| K[ReleaseStock]
    K --> L{StockReleased?}
    L -->|Not yet| M[Retry / manual handling]
    M --> K
    L -->|Yes| N[CANCELLED]
~~~

The order of refunding and releasing stock in this diagram is just one example policy. In practice they can run independently, provided each step's result is tracked individually so neither refund obligations are lost nor stock remains held indefinitely.

### Scenario D — Customer Clicks "Place Order" Twice

Two requests sharing the same **`Idempotency-Key`** and identical business payload should return **the same `orderId`/result** rather than creating two orders and charging twice. If the same key is sent with a different payload, the API should return a conflict or require a new key. Keys should be scoped by user/operation with a sensible retention period.

### Scenario E — Consumer Processes an Event Twice

Brokers typically aim for **at-least-once** delivery; events can arrive repeatedly. Consumers record processed **`eventId`** or operation IDs within the same local transaction as their business update. Receiving `PaymentSucceeded` twice must not create a second shipment or double-count paid totals.

## 8. Eventual Consistency, Outbox, and Reprocessing

There is a "danger gap" when a service performs two actions: (1) write to its database, (2) send an event. For example, Payment writes `SUCCEEDED` and crashes before sending `PaymentSucceeded`. Downstream systems may think the order is unpaid.

**Transactional Outbox** closes this gap with the following pattern:

1. Within **one local transaction**, Payment writes the transaction state and an outbox record describing `PaymentSucceeded`.
2. A publisher reads the outbox and sends the event to the broker.
3. The publisher marks it sent or tracks a checkpoint; on failure, it retries.
4. Consumers tolerate duplicate events and apply idempotency.

Outbox provides **at-least-once** delivery to the broker—it does not automatically guarantee exactly-once processing across every system. Thus **Outbox + idempotent consumers** usually go hand in hand. Likewise, Inventory, Shipping, and Order need mechanisms to avoid losing their own events.

**Eventual consistency** means Order might briefly still show `PENDING` after Inventory has reserved stock. That is cross-source state synchronization lag, not automatically a bug. Systems need bounded wait times, clear UX messaging, and stuck-order detection. Never treat "no event seen for a few seconds" as proof to charge or refund again.

### Retry Principles

- Retry with **exponential backoff + jitter** and explicit attempt/time limits; avoid tight infinite retry loops.
- Separate transient errors (timeouts, 503, rate limits) from terminal business errors (out of stock, invalid request).
- Call financially impactful APIs with a **stable idempotency key for the same payment operation**.
- Once retries are exhausted, route messages to error handling/dead-letter queues with alerts and controlled replay capability.
- For overdue operations, run a **reconciliation job** comparing Order–Payment–Inventory–Shipping states to resolve discrepancies against authoritative sources.

### Late or Out-of-Order Webhooks

A payment gateway can send a success webhook before its HTTP response finishes, send duplicates, or deliver it after the UI times out. Payment Service must verify webhook signatures, look up transactions via external reference, and reconcile state. Never infer state from callback arrival order alone; never treat unverified events as proof funds arrived.

## 9. Transaction, Data, and API Boundaries

Each service should execute changes under its authority within a local transaction:

- Order stores orders, line items, price snapshots at checkout time, and Saga progress.
- Inventory stores reservations tied to order IDs and SKUs, supporting reserve, confirm/consume, and release operations.
- Payment stores payment attempts, refunds, and provider reconciliations.
- Shipping stores shipments, tracking codes, and delivery status history.

Do not use a shared database and let Order directly update Payment's tables for "convenience." That breaks bounded-context independence and makes business invariants hard to control.

A minimal illustrative API:

~~~text
POST   /orders                  Create order and return orderId
GET    /orders/{orderId}        Get composite status
POST   /orders/{orderId}/cancel Request cancellation (with condition checks)
GET    /orders/{orderId}/events View user-facing event timeline
~~~

This is the **customer-facing API**. Internal services can communicate via commands/events over a broker, gRPC, or HTTP. Never force the frontend to call Inventory, Payment, and Shipping directly and stitch together a cross-service transaction itself.

**Security note:** authorization must ensure users can only view/cancel their own orders; event data returned to customers must strip internal IDs, tokens, sensitive data, and unnecessary internal error details.

## 10. Observability: Knowing Which Step an Order Is In

With an order flowing across multiple services, reading Order logs alone is insufficient. A baseline design should include:

| Signal | Example Fields to Record | Question Answered |
| --- | --- | --- |
| Structured logs | `orderId`, `sagaId`, `correlationId`, `eventId`, `service`, `outcome` | Which step failed? |
| Distributed tracing | Trace from `POST /orders` through Order, Inventory, Payment, Shipping | Where is it slow, which call timed out? |
| Metrics | overdue `PENDING` orders, `PaymentFailed` rate, shipment creation latency | Is there a widespread outage? |
| Business audit trail | timestamps of reservation, payment, refund, delivery | What evidence supports the final state? |
| Alerts/reconciliation | overdue `COMPENSATING`, payment `SUCCEEDED` yet Order not updated | Which orders need intervention? |

Example redacted log sequence:

~~~text
2026-11-11T10:00:01Z order  orderId=ORD-1001 sagaId=SG-1 event=OrderPlaced
2026-11-11T10:00:02Z stock  orderId=ORD-1001 sagaId=SG-1 event=StockReserved reservationId=RES-1
2026-11-11T10:00:04Z payment orderId=ORD-1001 sagaId=SG-1 event=PaymentSucceeded paymentId=PAY-9001
2026-11-11T10:00:06Z shipping orderId=ORD-1001 sagaId=SG-1 event=ShipmentCreated trackingCode=TRK-12345
~~~

These illustrative lines prove progress reached **shipment creation**, not that the package was delivered. Confirming delivery requires `ShipmentDelivered` evidence from the authoritative source.

A Saga tracking table helps operations see **current step, previous step, retry count, pending compensations, and processing deadlines**. That is essential when an asynchronous step spans minutes or days.

## 11. How to Test This Flow

When building a learning prototype, you can use mock services and a message broker to verify meaningful scenarios:

| Scenario | Expected Outcome |
| --- | --- |
| In stock, payment succeeds, shipping creates waybill | `PENDING` → `STOCK_RESERVED` → `PAID` → `FULFILLING`; `DELIVERED` only after `ShipmentDelivered` |
| Out of stock | `REJECTED`; no charge |
| Payment declined | Reservation released; order is not `PAID` |
| Payment succeeds but shipping fails forcing cancellation | Refund + release stock; compensation states tracked until confirmed |
| Resending `POST /orders` with same idempotency key | Does not create a second order or second charge |
| Replaying `PaymentSucceeded` twice | Business side effect applied only once |
| Publisher crashes after commit before publish | Outbox still publishes event; Saga advances |
| Payment gateway response lost | Reconcile status instead of blindly charging again |
| Late or out-of-order webhook/`ShipmentDelivered` | Does not erroneously regress order status |
| Notification failure | Logs/retries notification; does not undo payment or delivery |

For a demo, start with one dedicated database per bounded context (or simulated independent boundaries), one Saga state store, and one event publisher/consumer. Pick **one happy path and two failure flows** before expanding; the real value lies in seeing state transitions and compensating actions clearly.

## 12. Common Misconceptions

**"Microservices means calling HTTP sequentially from Service A to B to C."** HTTP is just one transport. For long-running workflows, asynchronous events and Sagas avoid holding connections open, though they add retry, idempotency, and monitoring responsibilities.

**"Order created means purchase succeeded."** The order may still be `PENDING`. API contracts must distinguish "request accepted" from "paid" and "delivered."

**"Rollback will automatically refund money and return stock."** There is no universal rollback across multiple databases and external payment gateways. Compensating workflows, confirmation checks, and exception handling must be designed explicitly.

**"The broker guarantees each event appears exactly once."** Do not rely on that assumption system-wide. Applications need business-level deduplication.

**"Timeout means that step failed."** Timeout only proves no result arrived in time. Query status/reconcile before taking financial actions.

**"`ShipmentCreated` means Delivered."** Creating a waybill only starts shipping; only genuine delivery confirmation from Shipping allows concluding delivered.

## 13. Self-Check Questions

1. If Order is created but Inventory reports out-of-stock, which step must definitely not run next in the illustrative flow?
2. Why must Inventory *reserve* rather than merely *check availability* before payment?
3. `PaymentSucceeded` was written to the database, but the event never reached Order. Which pattern allows safely publishing the event afterward?
4. If Shipping cannot create a shipment after `PaymentSucceeded`, which business actions must be tracked?
5. What happens if `PaymentSucceeded` is delivered twice? Which identifier prevents duplicate processing?
6. A customer sees `PENDING` while Payment Service has already collected money. How do you distinguish normal consistency lag from a genuine failure?
7. Why should a failed email notification not revert a `DELIVERED` order back to an earlier status?

One-sentence summary prompt to test yourself: **Accept order → reserve stock → confirm payment → create shipment → deliver; when a later step fails, compensate earlier steps and reconcile until state converges.**

## 14. Takeaways

Checkout in a Microservices architecture is **a multi-state business workflow** spanning services that own separate data. Each component must publish truths about its own work; the coordinator stitches those truths into the order journey. To make this flow reliable, design upfront for **idempotency, Saga/compensation, Outbox, controlled retries, callback verification, reconciliation, and observability**. The goal is not merely drawing arrows between services, but ensuring the system preserves accurate data and customer trust when any arrow fails.
