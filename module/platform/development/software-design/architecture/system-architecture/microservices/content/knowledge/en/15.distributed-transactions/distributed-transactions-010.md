# Comparing Approaches by Consistency Level and User Experience

> **Key takeaway:** Distributed transactions are not just about making multiple databases "succeed together or fail together." They are about deciding **which business invariants must hold immediately**, **which intermediate states the system can tolerate**, and **what promises are made to users** while multiple services participate. Local transactions, synchronous coordination, 2PC, TCC, Sagas, and event-driven eventual consistency have different strengths and limitations. No single approach fits every use case; the choice must weigh **consistency level, user experience, recoverability, and operational cost** together.

This lesson belongs to the **Distributed Transactions** topic within System Architecture and Microservices. It focuses on comparing options when an operation like ordering, reserving, paying, or transferring funds must coordinate multiple bounded contexts with separate databases and deployment schedules.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **atomicity, consistency, isolation, and durability** at the local transaction level from workflow-wide guarantees across services.
2. Identify invariants requiring immediate enforcement versus data that only needs to converge later.
3. Compare a single local transaction, synchronous multi-service calls, distributed transactions/2PC, TCC, and Saga orchestration/choreography.
4. Explain why HTTP 200, a broker ACK, or a timeout does not by itself prove the entire workflow completed.
5. Design UX around **`PENDING`, `CONFIRMED`, `FAILED`, `COMPENSATING`, `EXPIRED`** and status updates.
6. Formulate strategies for idempotency, timeouts, retries, outbox/inbox, reconciliation, and compensating actions.
7. Select approaches for payments, inventory holds, ticketing, fund transfers, reporting, and partner integrations.
8. Build a decision matrix balancing consistency, perceived latency, availability, complexity, and user tolerance.

## 2. Where do distributed transactions appear?

Suppose a customer clicks **Place Order**. The system has independent services:

~~~text
Browser
   |
   v
Ordering
   |---> Pricing      : Determine valid prices
   |---> Inventory    : Reserve item quantities
   |---> Payment      : Capture / authorize payment
   +---> Fulfillment  : Prepare delivery
~~~

Each service may persist data in a different database. Inside a SQL transaction in Ordering, you cannot automatically roll back Inventory's or Payment's database if another HTTP call fails.

Example failure scenario:

~~~text
1. Ordering creates Order(PENDING)        -> succeeds
2. Inventory reserves 2 items             -> succeeds
3. Payment captures funds                 -> succeeds
4. Ordering receives Payment response     -> timeout
5. Ordering does not know whether Payment captured funds
~~~

If Ordering assumes "timeout means no money taken" and retries with a new payment ID, the customer may be charged twice. If Ordering returns "order failed" while Inventory still holds stock, business data diverges. If an HTTP connection waits on every step to finish, user experience slows down and becomes fragile to any minor dependency issue.

**Distributed transactions require designing a state model and business commitments, not merely picking a transaction library.**

## 3. Three questions before choosing an approach

### Question A — What must never be wrong?

Examples:
- Inventory must never accept two reservations exceeding sellable stock.
- Payment must never execute twice for the same payment intent.
- A ledger must never drop a balancing accounting entry required by bookkeeping rules.
- A booking must never confirm two customers owning the same unique seat.

These invariants must be enforced at **the owner of the data and decision authority**, usually via local transactions, unique constraints, optimistic locking, or other atomic mechanisms.

### Question B — What can users wait for and tolerate?

Examples:
- Opening a catalog page: can wait a few hundred milliseconds, no cross-service transaction needed.
- Placing an order: some products need immediate confirmation, others permit `PENDING` for a few seconds.
- Booking flights: can show "Holding seat" and confirm afterward.
- Money transfers: users need confirmation the instruction was accepted, while final settlement may take time to verify.
- Updating reports: a one-minute lag is acceptable if a timestamp is shown.

### Question C — When part succeeds and the rest fails, what do we do?

- Can we **roll back atomically** within a single data source?
- Is there a real **compensating** action?
- Can we **temporarily hold resources** with an expiration window?
- Can we continue processing, retry safely, and reconcile?
- What status is displayed while the outcome remains undetermined?

Never use "eventual consistency" as a catch-all answer. Describe **through which mechanism it eventually converges, within what timeframe, and what users see prior to convergence**.

## 4. Distinguishing three layers of consistency

### 4.1. Consistency of local invariants

Inventory owns stock and reservations. Two concurrent orders must never push committed quantities past allowed limits. Validate/write atomically inside Inventory's database—for instance, via conditional updates inside a proper transaction.

This concerns **correctness at the invariant owner**, regardless of whether Ordering calls Inventory via REST, gRPC, or a queue.

### 4.2. Consistency of workflows across multiple contexts

An Order can sit in `PENDING` while waiting on Inventory and Payment. Each service executes its own local transactions, while the overall process follows a **state machine + coordination**.

Do not describe this as "all databases share ACID" unless a distributed transaction mechanism is genuinely configured with supporting resources. A Saga does not provide instantaneous atomic rollback; it provides a path to bring the system to an acceptable business state via compensation or recovery.

### 4.3. Consistency of derived read data

Dashboards, search indexes, or `OrderHistoryView` can update asynchronously from events. This is read-model eventual consistency. It must never authorize business logic to read a stale projection when deciding whether to charge funds or reserve stock.

**Rule:** Document explicitly what is an invariant, what is workflow state, and what is merely a read projection. All three layers can carry different consistency levels within the same system.

## 5. Why is local ACID insufficient across a distributed system?

Within a single database transaction, we refer to:

- **Atomicity:** a set of changes commits or rolls back as one transactional unit.
- **Consistency:** the transaction preserves enforced data constraints and rules.
- **Isolation:** concurrent transactions observe/affect each other according to isolation levels.
- **Durability:** committed outcomes survive per system guarantees.

Example:

~~~sql
BEGIN;
UPDATE inventory
SET available = available - 2
WHERE sku = 'SKU-1' AND available >= 2;

INSERT INTO reservations(reservation_id, sku, quantity, status)
VALUES ('R-101', 'SKU-1', 2, 'HELD');
COMMIT;
~~~

This SQL is illustrative; production code must verify affected rows, handle rollbacks on unmet conditions, enforce uniqueness/idempotency, and validate schemas. This transaction protects Inventory's data, yet **does not cover** Payment or Ordering transactions running on separate databases or transaction managers.

A Spring `@Transactional` on Ordering does not establish ACID across an HTTP request to Payment. Even if Payment returns 200, Ordering's transaction can still roll back afterward; explicit coordination is still mandatory.

## 6. Approaches to compare

The following table is a starting point, not an absolute ranking:

| Approach | Key Guarantee | Typical User Experience | Cost / Trade-off |
| --- | --- | --- | --- |
| **Single local transaction** | ACID within one owner/DB | Immediate outcome upon commit, easy to reason about | Scoped to one transaction owner; does not cover multiple services automatically |
| **Sequential sync RPC** | Caller learns each step response if received | Can wait for final outcome in one request | No cross-DB atomicity; tail latency/timeouts and unknown outcomes |
| **2PC / XA** | Atomic commit across resources truly supporting a coordinator | Can return result after global commit | Blocking, coordinator/lock/timeout overhead, availability and ops complexity |
| **TCC (Try–Confirm–Cancel)** | Controlled business-level pre-hold then confirm/cancel | Can show `PENDING` while holding resources | Every participant must implement reservations, expiry, and idempotency |
| **Saga orchestration** | Coordinates sequence of local transactions and compensations | Clear `PENDING` → `CONFIRMED`/`FAILED` | Coordinator, durable state, imperfect compensations |
| **Saga choreography** | Contexts react to domain events per contract | Asynchronous, progress updates possible | Harder global visibility, semantic coupling, loops/event ordering |
| **Outbox + event projection** | Reliable sync of derived data after commit | Read UI may appear stale, needing freshness UX | Lag, deduplication, replay, reconciliation; no replacement for transaction invariants |
| **Single source of truth + read model** | Invariant inside one owner, reads may lag | Clear command responses, lists update later | Requires read-after-write UX design |

Note: 2PC, TCC, and Saga manage **transactions/workflows**, whereas outbox protects **message emission** and read projections serve **queries**. Options are not mutually exclusive; a Saga often combines outbox and read projections.

## 7. Option 1 — Keep transactions inside one bounded context

Consider this first: **can invariants and data that must commit together live under one sensible owner?**

For example, a single Inventory Service executes `ReserveStock` and persists the `Reservation` in one transaction:

~~~text
Ordering -- ReserveStock(commandId) --> Inventory
                                         |
                                         v
                                   Local DB transaction
                                     - check available
                                     - reserve stock
                                     - record commandId
                                         |
                                         v
                                    Reserved/Rejected
~~~

Strengths:
- Easy to enforce invariants using database transactions and constraints.
- Commit/rollback outcomes are clear in one place.
- Fewer coordination components.
- Simpler debugging, testing, backups, and recovery than distributed transactions.

Limitations:
- When a business workflow charges an external partner and reserves warehouse stock, you cannot simply put both into one DB transaction while preserving independent ownership.
- Merging too many distinct bounded contexts just to share one transaction creates a rigid monolith.
- A single database does not automatically make all transactions serializable or contention-free; proper isolation and concurrency controls are still needed.

**Choose a local transaction when an invariant genuinely belongs to one owner.** Never introduce network hops between operations that must commit atomically inside the same context just to inflate service counts.

## 8. Option 2 — Synchronous RPC waiting for the final result

An application can invoke services sequentially:

~~~text
HTTP POST /orders
      |
      v
Ordering
  |--> Pricing.getQuote       [success]
  |--> Inventory.reserve      [success]
  |--> Payment.capture        [success]
  |--> Save Order.CONFIRMED
      |
      v
HTTP 201 Created
~~~

If all steps are fast, idempotent, and handle errors properly, users can get an immediate definitive answer in one request. Yet this is **not an atomic distributed transaction**.

### 8.1. Failure windows

Suppose Inventory reserves stock and Payment fails. Ordering must release the reservation or place the order into a remediation state. If the release call also fails, retries/reconciliation are required.

If Payment captured funds and the response was lost, Ordering cannot conclude failure. Query status by `paymentId` instead of retrying with a new ID.

### 8.2. Latency and availability coupling

If any step has high worst-case latency, overall latency grows. One successful request requires all dependencies to be up simultaneously. Multi-layer retries can amplify load.

Illustrative example:

~~~text
Pricing RPC                  60 ms
Inventory RPC               100 ms
Payment RPC                 240 ms
Ordering local + DB          90 ms
Network/gateway overhead     50 ms
---------------------------------
Sequential estimate         540 ms
~~~

This is a hypothetical model; total p95 does not equal the sum of individual p95s. Measure end-to-end traces under realistic load. If Payment occasionally takes several seconds, the endpoint can breach its SLO even when other steps are healthy.

### 8.3. When does it make sense?

- Few dependencies, stable latency, and final results required before responding.
- Each participant supports idempotency and status lookup after timeouts.
- Overall deadline and rollback/compensation exist when any step fails.
- Failed steps leave no unmanageable side effects.
- Load and availability meet product commitments.

**Synchronous RPC is not an automatic anti-pattern.** It becomes dangerous when authors assume a sequence of HTTP calls equals a global ACID transaction.

## 9. Option 3 — Two-Phase Commit (2PC) and XA

2PC coordinates commits across participating resources in two conceptual phases:

**Phase 1 — Prepare:** Coordinator asks participants to prepare to commit. Participants lock or constrain required state to honor the final decision.

**Phase 2 — Commit/Rollback:** Once participants are ready, the coordinator broadcasts commit or abort per protocol.

~~~text
                  Coordinator
                 /           \
          Prepare             Prepare
             v                 v
         Database A         Database B
          "ready"            "ready"
             \                 /
                   decision
                 /          \
              Commit       Commit
~~~

### 9.1. Benefits

When resources genuinely support 2PC and the coordinator is properly configured, the system achieves **atomic commits** across resources within the distributed transaction scope. This fits certain systems with centrally managed transaction infrastructure and strict atomicity needs.

### 9.2. Costs and limitations

- Participants may hold locks or resources throughout the prepared phase.
- Coordinator failures and recovery logs must be handled accurately.
- One unavailable participant can prolong blocking or fail global transactions.
- Across high-latency networks/clusters, resource hold durations and failure probabilities rise.
- Payment gateways, email APIs, webhooks, and most external systems **are not XA resources** capable of joining prepare/commit.
- 2PC does not provide a fast UX when waiting across networks and resources.

### 9.3. Does 2PC fit microservices?

It can fit specific contexts, yet for bounded contexts with separate databases and lifecycles—or external side effects—2PC is rarely a general-purpose solution. It increases infrastructure and runtime coupling across participants, hurting availability.

Never adopt 2PC solely because "we need high consistency." First identify which invariants need atomicity, which resources actually support 2PC, lock durations, network spans, and recovery procedures.

### 9.4. "Strong consistency" does not mean 2PC everywhere

A system can enforce strong invariants **inside each owner**, use Sagas to coordinate across contexts, and keep read projections eventual. Consistency must be specified per invariant and commitment rather than under a single blanket label.

## 10. Option 4 — TCC: Try–Confirm–Cancel

TCC is a business transaction pattern comprising:

1. **Try:** Reserve/register resources with an expiration without final settlement.
2. **Confirm:** Finalize consumption of reserved resources.
3. **Cancel:** Release/undo reservations if the workflow does not complete.

Ticket booking example:

~~~text
Booking
   |-- Try SeatService.reserve(seat, bookingId, ttl)
   |<-- HOLD_CREATED
   |
   |-- Try PaymentService.authorize(amount, paymentId)
   |<-- AUTHORIZED
   |
   |-- Confirm SeatService.confirm(holdId)
   |-- Confirm PaymentService.capture(paymentId)
   |
   +--> Booking.CONFIRMED
~~~

If unable to proceed, the Coordinator calls `Cancel` on still-valid holds.

### 10.1. When TCC fits

- Resources naturally have a distinct **temporary hold** state.
- TTLs/expirations and safe cancellation operations can be defined.
- Business owners accept reservations temporarily reducing available capacity.
- All participants expose explicit, idempotent Try/Confirm/Cancel APIs.
- Rules exist for when Confirm succeeds on one participant and fails on another.

### 10.2. UX trade-offs

Users may see:
- "Seat held for 05:00 minutes."
- "Confirming payment."
- "Hold expired, please select again."
- "Ticket confirmed."

This suits bookings or scarcity checkouts, provided you never promise "ticket purchased" while still at `HOLD_CREATED`.

### 10.3. Hard edge cases in TCC

- TTL expires while Payment is still processing.
- Cancel arrives before Try due to message delays.
- Confirm is retried after already succeeding.
- One participant confirms while another fails.
- Holds linger too long after coordinator crashes.
- Cases requiring actual refunds where authorization cannot merely be cancelled.

**TCC does not automatically make the whole flow ACID.** It establishes clearer business protocols, yet still demands durable state, idempotency, timeouts/recovery, and reconciliation.

## 11. Option 5 — Saga: multiple local transactions with compensations

A Saga is a sequence of business steps, each committing at its owning service, paired with compensating/remedial actions when a later step fails.

~~~text
T1: Create Order(PENDING)
         |
         v
T2: ReserveStock
         |
         v
T3: CapturePayment
         |
         v
T4: Confirm Order
~~~

If T3 fails after T2 succeeded:

~~~text
Payment failed
    |
    v
Compensation: ReleaseStock
    |
    v
Order FAILED / CANCELLED
~~~

### 11.1. Saga is not ACID rollback

Compensations are **new business operations**. Refunding captured money creates a separate refund transaction, takes time, and depends on the provider. Sending an "order cancelled" email does not erase the earlier confirmation email from the customer's inbox.

Therefore, post-compensation state is **business-equivalent**, not returning the entire world to its pre-transaction snapshot.

### 11.2. Saga orchestration

A coordinator/process manager owns the flow:

~~~text
                  [Order Process Manager]
                     |      |       |
                     v      v       v
                 Inventory Payment Shipping
                  command   command  command
                     ^      ^       ^
                     +------ events-+
~~~

Pros:
- Easy visibility into overall flow state and progress accountability.
- Straightforward timeouts, deadlines, compensations, and escalation.
- Progress tracked in one workflow record.

Trade-offs:
- Requires durable storage for the coordinator.
- Must avoid turning the coordinator into a home for other contexts' business rules.
- Adds workflow engine or process manager operations.
- Must handle coordinator restarts, duplicate events, and in-flight workflow migrations.

### 11.3. Saga choreography

Services react to domain events:

~~~text
Ordering -- OrderPlaced -------> Inventory
Inventory -- StockReserved ----> Payment
Payment -- PaymentCaptured ----> Ordering
Ordering -- OrderConfirmed ----> Notification
~~~

Pros:
- Contexts react independently through event contracts.
- Producers do not call each consumer synchronously.
- Suits flows without a central coordinator when semantics are crystal clear.

Trade-offs:
- Business flows easily scatter across many consumers.
- Harder to tell "who holds the overall state."
- Risk of event loops, duplicates, and missing events.
- Workflow changes can force multi-team coordination.

**Choreography does not mean zero coupling.** Event schemas, semantics, ordering, and consumer reactions form contract-level coupling.

## 12. Consistency level of Sagas: understanding it accurately

In a Saga, each service maintains **local ACID**, while the overall workflow has **observable intermediate states**.

~~~text
T0  Order created, status=PENDING
T1  Inventory reserved
T2  Payment pending
T3  Payment captured
T4  Order confirmed
T5  Analytics updated
~~~

Between T1 and T4, services hold differing states and aggregate reads may see "partial" results. Specify:

- What is the official workflow status?
- Which screens display `PENDING`?
- When may the customer take the next action?
- Can an order be cancelled mid-payment?
- If the user closes the browser, does the workflow keep running?
- How are undetermined timeouts handled?
- When does wait time expire and trigger compensation/reconciliation?

**Eventual consistency is meaningful when convergence rules, deadlines, and owners track non-converging cases.** Never assume "it will eventually be right" is a built-in guarantee of a message broker.

## 13. Option 6 — Asynchrony and projections for responsive UX

Steps like sending emails, updating analytics, and indexing search should stay off the checkout critical path when they do not determine purchase validity.

~~~text
POST /orders
     |
     v
Ordering commits Order + outbox
     |
     v
Response to browser

Outbox -> Event broker
            |-> Notification
            |-> Analytics
            +-> Search projection
~~~

Benefits: lower perceived latency for primary actions, lower availability coupling with auxiliary work.

Trade-offs: consumers can lag, events can duplicate, and projections may not reflect writes immediately. Distinguish **latency to ACK** from **latency to business completion**.

If mandatory steps like stock reservation or payment move asynchronous, Order must expose a clear `PENDING` state—never return `CONFIRMED` just because a message entered the broker.

### 13.1. Read-after-write gap

~~~text
10:00:00 POST /orders -> 201 Created, orderId=O-101
10:00:00 GET /my-orders -> read projection does not have O-101 yet
10:00:01 Projection receives OrderPlaced
10:00:01 GET /my-orders -> O-101 appears
~~~

This is not proof order creation failed. The UI can:
- Display the Order ID and status from the command response.
- Query authoritative status from Ordering for the newly created order.
- Use `operationId`/version tokens to poll while projections catch up.
- Show "updating" rather than encouraging customers to resubmit orders.

### 13.2. Async does not always improve UX

Users often prefer waiting an extra 300 ms to know a booking succeeded rather than getting "processing" and polling afterward. Conversely, generating a 30-second report should return a job ID and update later. Design around the psychology and risk of each action.

## 14. Consistency level and UX expectations: decision matrix

| Business Need | Required Consistency State | Appropriate Experience | Commonly Considered Approach |
| --- | --- | --- | --- |
| Reserve a unique seat | Atomic reservation at seat owner | Clear `HOLD`/`EXPIRED`/`CONFIRMED` | Local transaction + TCC/Saga |
| Place a multi-step order | Local invariants, converging workflow | `PENDING` then confirmed/failed | Saga orchestration or choreography |
| Charge once per payment intent | Idempotency/ledger at Payment owner | `PROCESSING`/`PAID`/`UNKNOWN` with lookup | Local payment transaction + workflow/reconciliation |
| Internal transfer within one ledger | Balance and entry invariants atomic | Result only after proper commit | Ledger local transaction if single owner |
| Cross-bank or partner transfer | Multi-party processing, clearing windows | Accepted/processing/settled | Workflow state + payment-network reconciliation |
| Send confirmation email | Does not alter order validity | Non-blocking for checkout | Outbox + async consumer |
| Revenue dashboard | Projection may be stale if disclosed | Display "last updated" timestamp | Event-driven read model/batch |
| Product search | Index data may lag slightly | Near-realtime results with caveats | Event-driven projection |
| Password change / access revocation | Specific security guarantees, often rapid updates | Owner-confirmed with session-invalidation strategy | Owner transaction + bounded policy propagation |
| Generate PDF report | Independent of purchase transaction | Queued job/progress/download | Queue/worker, status query |

This matrix guides discussion, **not a rigid lookup table**. A small shop's "order" might finish synchronously in a few hundred milliseconds; a multi-vendor marketplace may keep `PENDING` longer.

## 15. Distinguishing data consistency from UI clarity

A system can run internal eventual consistency while maintaining transparent, trustworthy UX if it:
- Reports statuses accurately.
- Provides `operationId` so requests are never lost.
- Never forces users to guess whether to retry.
- Sets UX timeouts and escalations beyond normal waits.
- Delivers truthful completion or failure notices.
- Prevents duplicate side effects on client retries.

Conversely, a system built on synchronous RPCs still delivers poor UX if:
- Screens hang indefinitely.
- Requests time out after money was deducted.
- UI reports "failed" when the order actually succeeded.
- No lookup ID is provided.
- No next step is given when a third party responds slowly.

**Technical consistency and user-perceived certainty are related, but not identical.**

## 16. Business states for long-running workflows

Illustrative state machine for Order:

~~~text
                   +---------+
PlaceOrder ------> | PENDING |
                   +----+----+
                        |
           +------------+-------------+
           |                          |
        success                     failure
           |                          |
           v                          v
     +-----------+             +--------------+
     | CONFIRMED |             | COMPENSATING |
     +-----------+             +-------+------+
                                       |
                          +------------+-----------+
                          |                        |
                      complete               needs review
                          |                        |
                          v                        v
                      +--------+            +---------------+
                      | FAILED |            | MANUAL_REVIEW |
                      +--------+            +---------------+
~~~

Real systems may add `PAYMENT_PENDING`, `RESERVATION_HELD`, `CANCEL_REQUESTED`, `EXPIRED`, or `REFUND_PENDING`. Do not invent excessive states unnecessary for UI and domain, yet never lump everything into a meaningless `FAILED`.

### 16.1. `UNKNOWN` differs from `FAILED`

If Payment times out, the outcome is **unknown** until verified by Payment. Never infer `FAILED`. Keep `PAYMENT_PENDING`, query status by `paymentId`, or await authenticated webhooks/events.

### 16.2. `COMPENSATING` differs from completed `CANCELLED`

A saga releasing stock or issuing a refund cannot yet promise "everything is back to normal." UI should display "Processing cancellation/refund" and advance to the terminal state only with completion evidence.

### 16.3. Users can close their browsers

Distributed workflows must continue based on **durable process state**, not an open HTTP connection. Upon logging back in, users look up results via `orderId`/`operationId`.

## 17. API contracts matching actual guarantees

### 17.1. Accepted for later processing

~~~http
POST /api/orders
Idempotency-Key: place-order-123
Content-Type: application/json

{"customerId":"C-7","items":[{"sku":"SKU-1","quantity":2}]}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/order-operations/OP-123

{
  "operationId": "OP-123",
  "orderId": "O-123",
  "status": "PENDING",
  "statusUrl": "/api/order-operations/OP-123"
}
~~~

This indicates the system durably accepted work to complete asynchronously. Never return HTTP 202 if the request was dropped or not durably persisted with processing accountability.

### 17.2. Resource created

~~~http
HTTP/1.1 201 Created
Location: /api/orders/O-123
Content-Type: application/json

{
  "orderId": "O-123",
  "status": "CONFIRMED"
}
~~~

201 means the resource was created per HTTP semantics; a `CONFIRMED` payload property must carry **guaranteed business meaning**. An Order resource can be created as `PENDING` with 201 if the contract clearly states the resource was created, without equating resource creation to completed payment.

### 17.3. Progress queries

~~~http
GET /api/order-operations/OP-123
~~~

Response:

~~~json
{
  "operationId": "OP-123",
  "orderId": "O-123",
  "status": "PAYMENT_PENDING",
  "updatedAt": "2026-11-12T08:05:10Z",
  "canCancel": true
}
~~~

Do not expose internal state details or sensitive data in public APIs. Statuses sent to the UI must be stable, well-contracted, and never leak payment secrets.

### 17.4. Never infer "safe to retry" solely from HTTP methods

`POST` can be made idempotent via owner-enforced idempotency keys, yet it is not automatically idempotent merely because the client resends the same payload. A timed-out request may have already created resources or side effects.

## 18. UX table across failure scenarios

| Scenario | Internal State | Suitable UI Message | System Action |
| --- | --- | --- | --- |
| Command durably accepted | `PENDING` | "Request received, processing" | Return `operationId`; continue workflow |
| Inventory definitively rejects | `OUT_OF_STOCK` | "Item is out of stock" | Close/adjust order without charging |
| Payment provider timeout | `PAYMENT_UNKNOWN`/`PENDING` | "Verifying payment, do not retry yet" | Query status by idempotency key / reconcile |
| Funds captured, hold failed | `COMPENSATING` | "Processing refund or support resolution" | Trigger refund/compensation; monitor |
| All conditions satisfied | `CONFIRMED` | "Order confirmed" | Emit event and send notification |
| Workflow failed and compensated | `FAILED`/`CANCELLED` | "Not completed, holds released" | Save audit state, allow new order when appropriate |
| Read projection lagging | Source confirmed, projection lag | "Updating details" | Read authoritative source or wait for projection |
| Manual review | `MANUAL_REVIEW` | "Additional verification needed" | Support queue and escalation SLA |

Responsible UX always distinguishes **outcome unknown**, **in progress**, **failed**, and **completed**.

## 19. Case study A — E-commerce checkout

### 19.1. Goal

Customer orders 2 limited-quantity items. System must prevent overselling, prevent duplicate charges, and never mark an order `CONFIRMED` without meeting prerequisites.

### 19.2. Illustrative workflow design

~~~text
Browser POST /orders (idempotencyKey)
        |
        v
Ordering: save Order(PENDING) + outbox command
        |
        v
Process Manager
  |-- ReserveStock(commandId, sku, quantity) -> Inventory
  |<-- StockReserved / StockRejected
  |
  |-- CapturePayment(paymentId, amount) ----> Payment
  |<-- PaymentCaptured / PaymentFailed
  |
  +-- Confirm Order / Compensate -> Ordering
                                   |
                                   v
                            OrderConfirmed/Failed
                                   |
                              Projection/Email
~~~

Inventory enforces stock invariants in Inventory's transaction; Payment enforces payment transactions and idempotency; Ordering maintains its state machine and orchestrates the flow.

### 19.3. When Inventory rejects

If stock is insufficient, the process manager marks Order `FAILED`/`REJECTED` per contract without initiating payment. UI accurately displays out of stock and lets the customer adjust quantities.

### 19.4. When Payment times out

Never issue a fresh payment request with a new `paymentId`. Query status using the existing operation ID, wait for trusted events/webhooks, and reconcile if needed.

### 19.5. When Payment succeeds, yet Order update fails

`PaymentCaptured` is a business fact that must be durably recorded. The process manager idempotently retries updating Order and publishes `OrderConfirmed` only afterward. If retries persist, alert and escalate; UI can show `PROCESSING`/`VERIFYING`.

### 19.6. When Payment fails after reservation

Issue `ReleaseStock` with a stable `reservationId`. If `ReleaseStock` times out, query status / retry safely. Never declare "stock released" before confirmation evidence arrives.

### 19.7. Should the HTTP request wait for every step?

If all steps are very fast, users can wait and receive `CONFIRMED` in one request. Yet this requires clear SLOs and failure semantics. With slow/uncertain Payments, returning `operationId` and `PENDING` is usually more honest, provided UX supports progress tracking.

## 20. Case study B — Ticketing and seat holds (TCC)

For a single seat, prevent two customers from simultaneously holding `CONFIRMED` bookings.

~~~text
1. SeatService.TryHold(seatId, bookingId, expiresAt)
2. PaymentService.Authorize(paymentId)
3. SeatService.ConfirmHold(holdId)
4. PaymentService.Capture(paymentId)
5. Booking.CONFIRMED
~~~

This is an **illustrative flow**; not every payment provider supports authorize/capture or requires this exact order. Real designs must define the business commit point and handle failures between every step.

### 20.1. Hold UX

Display:
- "Seat held for 04:59 minutes."
- "Verifying payment."
- "Booking confirmed."
- "Hold expired; funds were not captured or are being refunded per actual status."

Never promise a confirmed booking merely when `TryHold` succeeds.

### 20.2. What happens when a customer leaves the page?

TTLs must be enforced durably by the seat owner. Upon expiry, the reservation moves to `EXPIRED` and the slot frees per policy, even if the browser closed. Reconnecting UI must fetch authoritative state rather than trusting client-side countdowns.

### 20.3. Hard edge case: Payment captured, yet hold expired

Requires investigation, refund, or re-allocation workflows per policy with SLAs and notifications. This is why TCC still requires compensation, idempotency, deadlines, and recovery.

## 21. Case study C — Fund transfers and ledgers

Financial scenarios must distinguish two scopes:

### 21.1. Transfer between two accounts within one ledger owner

If one ledger system owns both debit and credit and accounting rules require atomic commits in a single capable database, **a local transaction** is usually preferable to splitting debit and credit into two microservices coordinated by a Saga.

~~~text
Ledger transfer command
       |
       v
One local transaction:
  validate transfer
  record debit entry
  record credit entry
  enforce balancing constraints
  commit
       |
       v
Transfer accepted/committed
~~~

This example assumes both operations and accounts live under one ledger owner. Proper concurrency control, overdraft checks, uniqueness, auditing, and reconciliation are still required; `BEGIN`/`COMMIT` syntax alone does not prove them.

### 21.2. Transfer across interbank or partner networks

When funds cross systems outside a shared transaction boundary, you cannot use `@Transactional` or 2PC with an external non-participant API. You need states like `SUBMITTED`/`PROCESSING`/`SETTLED`/`FAILED`/`RETURNED`, plus payment-network reconciliation and status notifications/lookups.

Never use eventual consistency as an excuse to show wrong available balances or skip balance checks. Ledger invariants must still hold locally.

### 21.3. Strict UX for money

- Users must receive a stable transaction reference.
- Never encourage creating a new transfer on timeout.
- Separate command-submitted state from settlement state.
- When outcomes are unknown, show "verifying" rather than baseless "failed" or "succeeded."
- Refunds/reversals are separate business transactions requiring full audit trails.

## 22. Case study D — Reporting and read projections

A revenue dashboard updates from `PaymentCaptured` and `RefundCompleted` events. UI tolerates a 10-second delay and displays a "Last updated" label.

~~~text
Payment Write DB
   |
   +-- outbox -> broker -> Analytics projection
                                   |
                                   v
                              Read DB/cache
                                   |
                                   v
                               Dashboard
~~~

Here the goal is not a global transaction, but **controlled convergent read data**. Events must be deduplicated, out-of-order updates handled, and reconciled with authoritative sources. If consumer lag hits 2 minutes, UI must not still claim "real-time revenue."

When an admin decides to issue a refund, the command goes to the Payment owner—never edit dashboard numbers to pretend a refund happened.

## 23. Conditions favoring or disfavoring each option

### 23.1. A single local transaction fits when

- Related invariants belong to the same bounded context/owner.
- Atomic commits are possible in one DB or unified transactional resource.
- Users require immediate results within that scope.
- No irreversible external side effects sit inside the transaction.

Unsuitable when cramming every enterprise feature into one database solely to avoid workflows.

### 23.2. Synchronous RPC fits when

- Direct answers are needed, few downstream dependencies, latency within SLO.
- Idempotency and unknown-outcome handling are implemented.
- Failure/compensation paths are explicitly designed.
- RPC chains are never mistaken for atomic transactions.

Avoid long chains that amplify tail latency and availability coupling.

### 23.3. 2PC fits when

- All participants genuinely support global transactions and recovery.
- Cross-resource atomic commit is a justified requirement.
- System tolerates locks, blocking, latency, and coordinator operations.
- Non-XA external side effects are handled separately.

Unsuitable if a participant is an HTTP payment provider lacking prepare/commit support.

### 23.4. TCC fits when

- Resources can be held temporarily, confirmed, or cancelled.
- TTLs and hold recovery exist.
- Every participant exposes clear Try/Confirm/Cancel contracts.
- Operations teams can manage leaked holds, timeouts, and partial confirmations.

Unsuitable when actions cannot be held/reversed or holds carry prohibitive cost.

### 23.5. Saga fits when

- Workflows span multiple local transactions across distinct owners.
- Intermediate states and compensations/remediation are explicitly defined.
- Reliable durable coordinators or event contracts exist.
- The business accepts deferred completion within defined convergence bounds.

Unsuitable if everything must switch state atomically at once with zero valid intermediate states or compensations.

### 23.6. Event-driven projections fit when

- Queries/reads can tolerate documented staleness.
- Multiple consumers react independently post-commit.
- Reducing synchronous fan-out for dashboards/search is desirable.
- Reliable event delivery, replay, deduplication, and reconciliation exist.

Never use stale projections to decide write invariants such as available balances or stock reservations.

## 24. Reliability primitives needed regardless of approach

### 24.1. Idempotency

Repeated write operations with the same intent must not duplicate business effects. For instance, Payment stores `idempotencyKey` and outcomes in a transactionally guarded store with unique constraints.

Keep the same key across retries—including after timeouts, deployment rollbacks, or redelivered webhooks. Never generate a fresh key for the same payment just to "make sure it goes through."

### 24.2. Transactional outbox

Persist state and outbox events in the same local transaction; a publisher emits to the broker and may emit duplicates. Consumers must be idempotent.

Does not automatically solve transactions across consumer databases or external payment APIs.

### 24.3. Inbox / deduplication

Consumers persist processed `eventId`/`commandId` using unique constraints or local transactions to block duplicate effects. If ACKs drop after commit, redelivery remains safe.

### 24.4. Bounded retries

Retry transient errors with backoff/jitter and deadlines; never retry permanent business rejections. If app, mesh, and gateway all retry independently, load multiplies—especially during downstream overload.

### 24.5. Timeouts and unknown outcomes

A timeout means **the caller did not receive a timely response**. It never proves the receiver did not commit. Query outcomes, verify authenticated events/webhooks, or reconcile.

### 24.6. Dead-letter handling and manual review

Messages that persistently fail need DLQ alerts and recovery procedures. Landing in a DLQ does not mean a Saga finished or refunded. Some cases must escalate to `MANUAL_REVIEW` with clear owners and SLAs.

### 24.7. Reconciliation

Cross-check records/transactions across owners per contract: captured amounts, active reservations, Order statuses, refund statuses. Reconciliation catches discrepancies invisible to transport metrics.

### 24.8. Observability

Propagate trace/`correlationId`, `operationId`, `commandId`, `eventId`, and step state. Metrics should include p95/p99 workflow duration, stuck-`PENDING` counts, retry counts, compensation failure rates, backlogs, reconciliation mismatches, and business outcomes.

## 25. Spring Boot: expressing a simple state machine

An Order state model might look like:

~~~java
package example.ordering.domain;

public enum OrderStatus {
    PENDING,
    RESERVATION_HELD,
    PAYMENT_PENDING,
    CONFIRMED,
    COMPENSATING,
    FAILED,
    MANUAL_REVIEW
}
~~~

Command DTO with stable identity:

~~~java
package example.ordering.application;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID customerId,
        String idempotencyKey,
        String sku,
        int quantity) {}

public record PlaceOrderResult(
        UUID orderId,
        OrderStatus status,
        UUID operationId) {}
~~~

Illustrative handler:

~~~java
package example.ordering.application;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderHandler {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final IdempotencyStore idempotency;

    public PlaceOrderHandler(
            OrderRepository orders,
            OutboxRepository outbox,
            IdempotencyStore idempotency) {
        this.orders = orders;
        this.outbox = outbox;
        this.idempotency = idempotency;
    }

    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        // Must enforce UNIQUE key/transaction to prevent races;
        // illustrative code only, not production-complete.
        var previous = idempotency.findResult(command.idempotencyKey());
        if (previous.isPresent()) {
            return previous.get();
        }

        var order = Order.createPending(
                command.customerId(), command.sku(), command.quantity());

        orders.save(order);
        outbox.save(OrderPlacedEvent.from(order));

        var result = new PlaceOrderResult(
                order.id(), OrderStatus.PENDING, order.operationId());
        idempotency.store(command.idempotencyKey(), result);
        return result;
    }
}
~~~

This is **conceptual code** with domain types/interfaces that must be implemented in real applications. Checking `findResult` and then `store` without an atomic constraint is **insufficient against concurrent requests**; production needs unique constraints, locks, or atomic insert-if-absent with conflict handling.

### 25.1. What does `@Transactional` cover?

`@Transactional` normally manages transactions within one local resource configured on Spring's transaction manager. Never write:

~~~java
@Transactional
public void placeAndCharge() {
    orderRepository.save(order);
    paymentHttpClient.capture(paymentId); // external side effect
}
~~~

expecting Order rollback to roll back Payment. Payment may have committed in its own system. Workflows, idempotency, and compensation/reconciliation are required.

## 26. Process Manager / Saga orchestration: pseudocode sketch

~~~text
on OrderPlaced(event):
    load durable orderProcess(event.orderId)
    if step not completed:
        send ReserveStock with stable commandId
        persist step RESERVATION_REQUESTED

on StockReserved(event):
    deduplicate eventId
    persist reservationId and step RESERVED
    send CapturePayment with stable paymentId
    persist step PAYMENT_REQUESTED

on PaymentCaptured(event):
    deduplicate eventId
    persist paymentId and step PAID
    command Ordering.ConfirmOrder
    persist workflow completion when confirmed

on PaymentFailed(event):
    deduplicate eventId
    send ReleaseStock(reservationId) idempotently
    persist COMPENSATING until release confirmed

on timeout:
    do NOT guess success/failure
    query owner by stable operationId
    retry safely or escalate to reconciliation
~~~

**Never send commands while holding step state solely in RAM.** A process manager needs durable storage to preserve progress across restarts. When state writes and message sends must stay consistent, use an outbox. Handle duplicate transitions, concurrency, and per-aggregate/`operationId` ordering.

### 26.1. Coordinators should not own all business rules

The Process Manager owns sequencing and workflow state. Inventory still decides whether stock can be held; Payment still decides payment state. Never pull domain ownership into the coordinator just for call convenience.

### 26.2. Choreography requires explicit correlation

When using choreography, events must carry `correlationId`/`causationId`, `eventId`, `aggregateId`, schema versions, and stable business semantics. Without them, matching a `StockReserved` event to the right `OrderPlaced`—especially across retries—becomes very hard.

## 27. Spring Boot: honest status API example

An endpoint can return 202 for an in-flight workflow:

~~~java
package example.ordering.api;

import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderCommandController {
    private final PlaceOrderHandler handler;

    public OrderCommandController(PlaceOrderHandler handler) {
        this.handler = handler;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResult> place(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody PlaceOrderRequest body) {
        var result = handler.handle(
                new PlaceOrderCommand(
                        body.customerId(), key, body.sku(), body.quantity()));

        URI statusUri = URI.create(
                "/api/order-operations/" + result.operationId());

        return ResponseEntity.accepted()
                .location(statusUri)
                .body(result);
    }
}

record PlaceOrderRequest(UUID customerId, String sku, int quantity) {}
~~~

Important notes:
- `Idempotency-Key` must be persisted and enforced, not just parsed from headers.
- `customerId` should not be the sole authorization source for "order as me"; use the authenticated principal/tenant context.
- 202 is only valid when the request is durably accepted with ongoing progress.
- Once complete, the `GET` status endpoint must return reliable outcomes.
- When some steps fail, do not automatically flip the whole Order to `FAILED` if compensation or manual review is required.

## 28. Handling retries and timeouts from the user's perspective

### 28.1. Client timeout after server created the Order

The user sees a long spinner and loses connection. If the client resubmits `POST` with a new `idempotencyKey`, a duplicate order may be created.

Design approach:
- Generate the idempotency key per **order placement intent**, keeping it across retries.
- Backend persists key → operation/order mapping with sufficient retention.
- Clients can `GET` operation status via `operationId` or reuse the key.
- While no final outcome exists, UI displays "checking status" rather than "failed."
- Only allow "place new order" when the user explicitly confirms a fresh intent.

### 28.2. Payment timeout

Never show "not charged" without verification. Display:
- "We are verifying the payment status for this transaction."
- "No need to pay again right now."
- "You can track progress using your transaction reference."

Avoid fixed-time promises unless the system has a measured SLA backing them.

### 28.3. Time-consuming compensation

If funds were captured and a refund is in flight, the UI needs two separate facts:
- Payment transaction was captured.
- Refund request is currently processing.

No transaction rewinds time; a successful refund may appear on bank statements later due to external settlement rails.

## 29. Common misconceptions

**"Using 2PC guarantees the best UX."**  
Atomic commits do not equal low latency or high availability. 2PC can hold locks, block during participant/coordinator failures, and cannot span non-XA APIs.

**"With Saga, everything eventually rolls back automatically."**  
Compensation is a separate business workflow that can fail or be incomplete. State, retries, reconciliation, and manual handling are required.

**"HTTP 200 means every service committed."**  
An API response means only what its contract guarantees—not automatic commits across all downstream systems.

**"Timeout means no payment was collected."**  
A timeout only means the caller missed the response. Verify against a stable ID.

**"Eventual consistency means data can stay wrong indefinitely."**  
Without monitoring/recovery, that is uncontrolled inconsistency, not sound eventual consistency. Expected bounds and convergence mechanisms are mandatory.

**"Message queues make the whole workflow exactly-once."**  
Broker delivery guarantees do not span external databases or payment providers. Business-effect idempotency remains required.

**"TCC is always better than Saga."**  
TCC requires every participant to support Try/Confirm/Cancel and manage holds; many workflows cannot. Saga offers broader flexibility, though compensations carry limits.

**"Every step must block the user."**  
Emails and analytics can run asynchronously when they do not govern checkout validity. Keep only essential steps on the critical path.

**"Returning 202 solves latency."**  
Faster ACK latency does not shorten completion time or eliminate background failures. UX still needs tracking/status and escalation.

**"Read projections can decide payments/inventory."**  
Projections can lag. Write decisions must consult the invariant owner.

**"Splitting services smaller always improves consistency."**  
Splitting an invariant across service boundaries creates harder distributed transactions. Draw boundaries around business capabilities and data ownership.

## 30. Capturing decisions in an ADR

An Architecture Decision Record for distributed workflows should document:

~~~text
Title: Checkout cross-service consistency approach

Business promise:
  - Customer receives Order ID immediately after durable acceptance.
  - Display CONFIRMED only once stock is reserved and payment captured.
  - Never encourage retrying payment when payment result is unknown.

Invariants and owners:
  - Inventory: no overselling, atomic reservations.
  - Payment: idempotent capture per payment intent.
  - Ordering: valid Order state transitions.

Options evaluated:
  - Synchronous RPC chain
  - 2PC (not applicable to external payment)
  - TCC (where reserve/authorize operations exist)
  - Saga orchestration
  - Saga choreography

Choice:
  - Durable saga orchestration + local transactions + outbox/inbox.

Consistency:
  - Strong invariants within owners.
  - Workflow PENDING between steps.
  - Order read projection eventual; authoritative status endpoint available.

UX:
  - HTTP 202 + operationId.
  - Polling/SSE for progress, reconnect to GET status.
  - Distinguish payment unknown, compensating, failed, confirmed.

Recovery:
  - Stable operation/command IDs, idempotency, retry, reconciliation.
  - Timeouts, compensation policy and manual-review escalation.

Metrics:
  - Workflow p95 completion time, stuck PENDING age,
    compensation failures, duplicate attempts and mismatches.

Rollback / deployment:
  - Version-compatible contracts and durable state migration.
~~~

ADRs must explain why alternatives did not fit the use case, not merely list the chosen stack.

## 31. Decision process by consistency level and UX

### Step 1 — State business invariants clearly

List what must never fail, owners, and transaction boundaries. Keep invariants inside a single owner's local transaction whenever sensible.

### Step 2 — Identify user-acceptable states

Can you show `PENDING` for 5 seconds? Can holds last 5 minutes? Is a 300 ms response mandatory? Not every flow needs "instant success" UX.

### Step 3 — Inventory actual resources/participants

Which databases, services, and third parties participate? Do any support 2PC/XA? Are authorize/capture or reservation TTL APIs available? Never select a pattern relying on nonexistent capabilities.

### Step 4 — Map happy paths and failure paths

Diagram each step, failure windows, compensations, and unknown outcomes. Who persists durable progress and determines final status?

### Step 5 — Choose the minimal sufficient mechanism

Local transaction if sufficient. Sync RPC if short and immediate answers are mandatory. TCC if resources naturally support holds. Saga to coordinate multiple local transactions. 2PC only when resources support it and full-scope atomic commits justify the cost. Async projections primarily for read needs.

### Step 6 — Define the UX contract

States, status endpoints, `operationId`, retry buttons, cancellation policies, error and completion messages. Distinguish "accepted," "processing," "undetermined," "confirmed," and "compensated."

### Step 7 — Fault-test and reconcile

Simulate post-commit timeouts, duplicate events, lost ACKs, process restarts, unavailable participants, retry storms, compensation failures, and replays. Measure real outcomes beyond happy paths.

### Step 8 — Operate against business SLOs

Monitor workflow completion times, stuck operations, compensation rates, overdue pendings, reconciliation mismatches, and user complaints.

## 32. Practice scenarios

### Scenario 1 — Should 2PC be used for checkout?

Ordering uses PostgreSQL, Inventory uses PostgreSQL, and Payment is an external API provider lacking prepare/commit support. A team proposes 2PC across all three.

**Hint:** XA cannot span Payment if the provider does not participate. Use local transactions per owner, workflow state, idempotency, and compensation/reconciliation; Saga/TCC applies if payment supports authorize/capture.

### Scenario 2 — When is a local transaction better than a Saga?

One ledger service owns both internal accounts and must post balanced debit/credit entries. Should it split into two microservices with a Saga to "follow microservices"?

**Hint:** No. A local transaction inside the proper owner protects the invariant. Splitting an invariant across service boundaries solely to distribute adds unnecessary complexity to correctness.

### Scenario 3 — Payment timeout

Payment captured successfully, yet the response was lost. Ordering marks `FAILED`, and the customer retries with a new ID. What is the risk?

**Hint:** Double charging and diverged Order state. Preserve `paymentId`/`idempotencyKey`, query status, wait for verified events/webhooks, and reconcile; UI should show verifying/unknown rather than definitive failure.

### Scenario 4 — Reservation expires during payment

`SeatService` `TryHold` lasts 5 minutes; Payment takes 6 minutes; booking attempts to confirm after expiry.

**Hint:** Never `CONFIRM` an `EXPIRED` hold. Choose realistic deadlines/TTLs, bounded extensions if allowed, and compensation/refunds if payment succeeded after losing the seat.

### Scenario 5 — Order stuck `PENDING` too long

A Saga creates a `PENDING` order and `StockReserved` gets stuck in the DLQ. The system waits forever.

**Hint:** A DLQ is not the end of a workflow. Set alerts, timeout SLAs, safe replays, source-owner queries, compensation, or manual review. UI must inform users of progress or failure.

### Scenario 6 — Email fails after Order `CONFIRMED`

The email provider returns 500 after Order is confirmed. Should Order roll back and fail checkout?

**Hint:** If email is not a prerequisite for order validity, no. Use outbox/events + notification consumer retries, keep Order confirmed, and track email delivery separately.

### Scenario 7 — Saga compensation does not completely reverse

Booking sent a confirmation email and captured payment, then ran out of inventory. After refunding, is everything as if nothing ever happened?

**Hint:** No. The sent email, customer trust, transaction fees, and refund delays are irreversible consequences. Communicate clearly and support the customer rather than equating compensation to ACID rollback.

### Scenario 8 — Stale dashboard

An analytics projection lags 30 seconds while sales change. Should dashboards use the projection?

**Hint:** Depends on requirements. If 30-second staleness is acceptable, show the update timestamp and monitor lag. If final settlement numbers are required, use authoritative/reconciled sources with explicit reporting contracts.

### Scenario 9 — Overly complex choreography

Six services react via events and nobody knows whether an order completed. How to address it?

**Hint:** Introduce `correlationId`/`causationId`, explicit event contracts, and observability; consider a process manager/orchestrator where clear accountability is needed. Do not just add another event to paper over coupling.

### Scenario 10 — Fast but dishonest UX

Frontend shows "Payment succeeded!" right on broker ACK before Payment runs. The user leaves and Payment fails.

**Hint:** Broker ACK differs from captured. Return `PENDING`/processing with a tracking link; report success only upon a verified business fact from the Payment owner.

### Scenario 11 — Duplicate orders from retries

Client sends `POST /orders`; server saves the order and times out. Client automatically resubmits `POST`. How to protect?

**Hint:** Keep a stable idempotency key across retries, enforce uniqueness in Ordering, and return the result of the same `operationId`/`orderId`. If the user genuinely wants a second order, that is a new intent with a new key.

### Scenario 12 — Choosing sync vs. async for a step

Pricing quotes in 50 ms, Inventory reserves in 80 ms, Payment has a 10-second p99 tail. Product allows a "Verifying" screen.

**Hint:** Keep fast quote/validation synchronous if needed, create Order `PENDING`, and handle Payment via a durable workflow with timeouts and status updates instead of holding an HTTP connection open 10 seconds. Still define policies if the user cancels or pays after leaving the screen.

### Scenario 13 — Can a read model reserve stock?

Inventory's read projection reports 5 left; two customers concurrently order 4 each. Can both become `CONFIRMED`?

**Hint:** No. The Inventory owner must check and write reservations atomically. Read projections are display estimates bounded by freshness contracts.

### Scenario 14 — 2PC hangs requests

A participant prepared, and the coordinator lost connectivity. Locks stay held and APIs time out. Which trade-off does this illustrate?

**Hint:** Atomic commit protocols carry blocking and recovery complexity; they do not inherently maximize availability or latency. Coordinator recovery and lock duration assessment are critical.

### Scenario 15 — Compensation failure

`PaymentCaptured` occurred, the Inventory reservation released, yet `RefundPayment` fails due to partner API errors.

**Hint:** Never prematurely mark "refunded." Keep `REFUND_PENDING`/`MANUAL_REVIEW`, retry idempotently, reconcile, and support customers per SLA. A refund is a new transaction with its own lifecycle.

## 33. Distributed transaction design checklist

### Invariants and state models
- [ ] Every business invariant and its owning service are explicitly named.
- [ ] Considered consolidating invariants into sensible local transactions.
- [ ] Distinguished local ACID from workflow consistency and read projections.
- [ ] State machine models `PENDING`, `CONFIRMED`, `FAILED`, `UNKNOWN`/`COMPENSATING` where needed.
- [ ] Preconditions for every state transition are accurately defined.

### Mechanism selection
- [ ] Compared sync RPC, 2PC, TCC, Saga, and async projections against requirements.
- [ ] If 2PC chosen, verified all resources support global transactions and recovery.
- [ ] If TCC chosen, designed Try/Confirm/Cancel, TTLs, and idempotency.
- [ ] If Saga chosen, defined real compensations, durable progress, and coordination owner.
- [ ] If choreography chosen, defined clear event semantics, correlation, and observability.

### Reliability and consistency
- [ ] `IdempotencyKey`/`operationId` remains stable across retries and rollouts.
- [ ] Timeouts are handled as unknown outcomes where appropriate.
- [ ] Outbox/inbox and event deduplication exist when using messaging.
- [ ] Out-of-order, duplicate, lost ACK, and consumer restart cases are handled.
- [ ] Deadlines, retry/backoff, DLQ, reconciliation, and manual escalation exist.
- [ ] Stale projection data is never used to decide write invariants.
- [ ] Can explain precisely how "eventual consistency" converges.

### UX and contracts
- [ ] API distinguishes accepted, resource created, and business confirmed.
- [ ] Status endpoint/`operationId` exists and supports reconnection.
- [ ] UI distinguishes pending, unknown, failed, compensating, and completed.
- [ ] Cancellation/expiration and compensation policies are communicated clearly.
- [ ] Retrying monetary/seat actions while prior outcomes are unknown is discouraged.
- [ ] Expected latency and SLA-breach notifications are defined.

### Operations
- [ ] End-to-end tracing uses `operationId`/`traceId`.
- [ ] Metrics track workflow duration, stuck states, and compensation failures.
- [ ] Reconciliation runs across owners and handles mismatches.
- [ ] Chaos/failure tests cover critical failure windows.
- [ ] Manual review owners and incident runbooks exist.
- [ ] Latency, throughput, availability, and infrastructure costs are evaluated.

## 34. Key Takeaways

1. **Protect invariants at the right owner** with proper transactions and concurrency control; never push hard invariants onto message-broker consistency.
2. **A local transaction is the simplest option** when data must mutate atomically within a single bounded context.
3. **Synchronous RPC gives direct responses, not global ACID transactions.** Deadlines and unknown outcomes still require handling.
4. **2PC delivers atomic commits across supporting resources** at the cost of blocking, locks, and operational overhead; it does not fit arbitrary external APIs.
5. **TCC fits resources that can be held temporarily**, while Saga fits workflows spanning multiple local transactions requiring compensation/remediation.
6. **Saga is not time reversal:** compensations take time, can fail, and cannot undo every effect.
7. **Eventual consistency requires state machines, convergence, and reconciliation**, not just queues.
8. **Good UX does not always mean "instant success."** Honest `PENDING`/`UNKNOWN` states and reliable `operationId`s beat false promises.
9. **Idempotency, outbox, safe retries, tracing, and reconciliation** are essential foundations regardless of transaction pattern.
10. **Final choices depend on business needs and UX:** where consistency is needed, who holds decision authority, how long users can wait, and what happens when part succeeds while another part remains incomplete.
