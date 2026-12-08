# Constraints That Must Be Enforced Inside the Owning Service

## 1. Context: Where Do Checks Actually Take Effect?

In a microservices system, each business capability may have its own API, database, and owning team. When a user performs an action such as reserving a ticket, deducting stock, issuing a refund, or activating an account, multiple layers can validate inputs:

- The UI validates data for guidance and fast feedback.
- The API gateway checks identity, routing, and general access limits.
- The calling service may check preconditions before sending a request.
- The service owning the business capability decides whether the action is permitted.
- The database can enforce certain constraints at the storage layer.

Checks in outer layers reduce mistakes and improve UX, yet they **never replace enforcement in the authoritative service**. Observed values may be stale, rules may change, clients may bypass the UI, messages may be duplicated, and two requests may arrive simultaneously.

**Core principle:** If a service has authority to confirm a business action, that service must protect any constraints the action could violate—right at decision time and inside an update mechanism resilient to concurrent contention.

Example: The UI displays “1 ticket remaining.” Two customers click buy at the exact same instant. If both rely only on the earlier `GET`, the system could sell two tickets. The Reservation service must check allocation eligibility itself and perform a conditional write or an appropriate transaction.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish input-format validation, authorization, business preconditions, and **business invariants**.
2. Identify which service is responsible for enforcing a constraint in a multi-service system.
3. Design write paths that validate and mutate state atomically at the required scope.
4. Handle concurrency, duplicate requests, stale data, late events, and network failures without breaking invariants.
5. Recognize which constraints require immediate enforcement versus asynchronous workflows and reconciliation.
6. Write API contracts, concurrency tests, and operational criteria reflecting true ownership.

## 2. Kinds of Constraints That Should Not Be Lumped Together

The word “validation” is often used for every kind of check. In service design, classify them so you know who owns them and when they must run.

| Kind | Example | Primary Enforcement Point |
|---|---|---|
| **Format and syntax** | Quantity is a positive integer; email has valid syntax | Client checks early; API/service re-checks |
| **Access permissions** | User may cancel only their own order | Authoritative service, based on verified identity and policy |
| **Business preconditions** | Cancel only before shipment; reserve tickets only while session is open | Service owning the state/decision |
| **State invariants** | Issued tickets never exceed capacity; refunded amount never exceeds refundable amount | Owning service + transaction/conditional write |
| **Uniqueness** | A booking code is created at most once within scope | Owning service, typically backed by a datastore unique constraint |
| **Referential consistency** | Order references valid product/customer per policy | Service checks at its boundary and via contracts with relevant owners |
| **Cross-service rules** | Confirming an order requires valid reservation and payment outcomes | Workflow-owning service combining authoritative results from each service |
| **Display rules** | Warning when data lags; disabled action buttons | UI/BFF, never the final enforcement point |

**Key point:** Syntactic constraints can be checked in multiple places for early feedback. Invariants protecting money, entitlements, quantities, or state transitions must be enforced at the decision authority, typically alongside the write operation.

## 3. Who Is the Owning Service?

A service owns a decision when it controls the meaning of that decision, the authoritative data, and valid mutation paths.

Examples in an e-commerce platform:

| Capability | Decisions Belonging to Owner | Constraints to Protect |
|---|---|---|
| Inventory | Whether stock can be reserved or released | Never reserve beyond allocatable stock; repeated release must not double-effect |
| Order | Whether an order can be confirmed, cancelled, or transitioned | Never confirm a cancelled order; never finalize until business criteria are met |
| Payment | Whether money can be captured or refunded | Never charge twice for one request; never refund beyond permitted cap |
| Pricing | Whether a quote is valid under policy | Prices, fees, discounts, and validity windows are determined consistently |
| Enrollment | Whether a learner can enroll | Never exceed seat capacity; prevent duplicate enrollments outside policy |
| Identity/Account | Whether identity and account status are active | Enforce permissions, lockouts, and security limits per policy |

Never infer ownership merely from a controller name or table name. Ask: **Who has complete information and accountability to answer “allowed or rejected?”; who can explain it when an incident happens?**

If two services both write to the same data or both hold authority to conclude the same invariant, boundaries are blurred. Either consolidate the decision under one owner or decompose it into two independent invariants with explicit contracts.

### 3.1. Ownership Differs from Read Access

Order can read stock quantities for display or UX optimization. Yet read access never grants Order the right to assert that quantity can be reserved. Inventory alone holds authority to process reservation requests at execution time.

Similarly, Shipping may consume an event indicating an order was paid. Shipping must not independently conclude a transaction succeeded based merely on a “Paid” flag inside a potentially stale projection.

### 3.2. Ownership Does Not Automatically Require a Separate Process

Inside a modular monolith, an Inventory module can own the exact same invariants that a standalone `inventory-service` will later own. What comes first is **one owner on the write path and one place enforcing rules**. Physical deployment splitting is a separate architectural decision driven by operational and release needs.

## 4. Why Pre-Checks in Clients or Calling Services Are Insufficient

### 4.1. Time-of-Check to Time-of-Use (TOCTOU) Bugs

Suppose stock has one unit remaining:

    10:00:00.000  Client A: GET /inventory/SKU-7  -> available=1
    10:00:00.010  Client B: GET /inventory/SKU-7  -> available=1
    10:00:00.020  Client A: POST /reserve qty=1
    10:00:00.030  Client B: POST /reserve qty=1

Both reads were accurate at read time. Yet both reservations cannot succeed if overselling is forbidden. Checking via `GET` followed by an unconditional `UPDATE` creates a race condition.

The fix is not “make `GET` faster,” but **checking the condition inside the same atomic decision mechanism that mutates state**: conditional update, lock, serializable transaction, atomic compare-and-set, or a single owner serializing commands per key as infrastructure allows.

### 4.2. Clients Are Not Trust Boundaries

A web app may hide the “Refund” button when a user lacks permission. Yet users, automated scripts, or attackers can still send direct requests. Therefore, the Refund-handling service must verify identity, tenant context, and authorization on the **specific target transaction**, along with business preconditions.

Never treat a client-supplied `isAdmin=true` flag as proof of authority; services must rely on verified credentials/tokens and trusted policy sources. Outer security layers catch bad traffic early, while the owner holds ultimate authority on sensitive mutations.

### 4.3. Read Results May Be Stale

An event-updated read model may lag by a few seconds. That is acceptable for order history, search pages, or dashboards per contract. Yet when finalizing an order, allocating a seat, or issuing a refund, the service must consult the appropriate **authoritative state**.

Never treat a projection as the decision source simply because observed lag is usually tiny. What matters is worst-case correctness guarantees, not average speed.

### 4.4. Some Requests Will Be Sent More Than Once

Network timeouts cause clients to retry identical commands. Queues redeliver events after consumer crashes. If a service applies effects once per message delivery, it risks charging or allocating multiple times.

The owning service must define **idempotency** and execution tracking to handle repeated requests. This is a business constraint on *the same intent*, not just a gateway retry setting.

## 5. Designing an Authoritative Command

A command-style API should express **business intent**, rather than opening a backdoor to mutate arbitrary state fields.

Instead of letting Order call:

~~~http
PATCH /inventory/SKU-7
Content-Type: application/json

{ "available": 0 }
~~~

consider:

~~~http
POST /inventory/reservations
Idempotency-Key: order-123-reserve-v1
Content-Type: application/json

{
  "orderId": "ord-123",
  "sku": "SKU-7",
  "quantity": 1
}
~~~

Inventory executes the corresponding steps itself:
1. Authenticate caller, tenant, and command permissions.
2. Validate structure, data types, bounds, and `quantity`.
3. Check SKU status, reservation policy, and customer caps if applicable.
4. Check whether the request was already processed under the idempotency key.
5. Perform stock check and mutation inside a transaction or appropriate atomic operation.
6. Store reservation outcome plus metadata for retries/auditing.
7. Return status with published semantics—such as `RESERVED`, `REJECTED`, or `PENDING` per contract.

**Conceptual step order does not replace concurrency control.** Two requests can still pass step 3 simultaneously, so step 5 must enforce the invariant at write time. Idempotency checks likewise require uniqueness/locking so parallel requests do not both execute the effect.

### 5.1. Meaningful Response Statuses

Contracts can define:
- **`RESERVED`:** A valid reservation was recorded successfully.
- **`INSUFFICIENT_STOCK`:** Authoritative source rejected due to lack of quantity.
- **`INVALID_REQUEST`:** Malformed input data.
- **`FORBIDDEN`:** Caller lacks permissions for the requested scope.
- **`CONFLICT`:** Concurrent state change or improper idempotency-key reuse.
- **`PENDING`:** Request was durably accepted, though final decision is pending.
- **`UNAVAILABLE / UNKNOWN`:** Outcome cannot yet be determined; clients must never assume success or failure.

HTTP status codes convey only part of the semantics. For example, `202 Accepted` indicates the request was accepted per contract, not that the reservation is already active.

## 6. Enforcing Invariants in the Database

### 6.1. Atomic Conditional Update

Example reserving stock when `available` tracks unallocated units:

~~~sql
UPDATE inventory_stock
SET available = available - :quantity,
    reserved = reserved + :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

Requirements:
- Validate `quantity > 0` and upper bounds before running.
- Check **affected row count**: exactly one updated row is part of acceptance; `0` rows means the stock cannot be reserved under current conditions.
- Execute in the same transaction as inserting the reservation and outbox record when those must remain atomic.
- Enforce a unique constraint or equivalent so one intent cannot create multiple reservations.
- Handle rollbacks, deadlocks, timeouts, and retries per datastore semantics.

This avoids a blind `SELECT` followed by an unconditional `UPDATE`. The `WHERE` predicate and `UPDATE` execute as a single conditional operation under the database's transaction/atomicity guarantees.

### 6.2. Unique Constraints Are More Than an Optimization

Suppose a student may enroll only once in each active course. Writing only:

~~~text
if (!existsEnrollment(studentId, courseId)) {
    insertEnrollment(studentId, courseId);
}
~~~

lets two concurrent transactions both observe “does not exist yet.” A properly scoped unique constraint prevents duplicate writes:

~~~sql
CREATE UNIQUE INDEX uq_enrollment_student_course
ON enrollment(tenant_id, student_id, course_id);
~~~

This works if policy allows **at most one row per student-course pair**. If historical re-enrollments are allowed with only one *active* enrollment at a time, you need a conditional/partial index, a business lock, or another design suited to your datastore. Never copy constraints without understanding uniqueness scope.

The service must translate unique-violation errors into clear business outcomes instead of leaking raw SQL errors to clients.

### 6.3. Check Constraints and Foreign Keys

Within a single database owned by one service, `NOT NULL`, `CHECK`, `FOREIGN KEY`, and `UNIQUE` constraints strongly protect storage integrity.

Example:

~~~sql
CREATE TABLE wallet (
    wallet_id VARCHAR(64) PRIMARY KEY,
    balance_minor BIGINT NOT NULL,
    CHECK (balance_minor >= 0)
);
~~~

If a wallet permits overdrafts under policy, `CHECK (balance_minor >= 0)` would violate business rules. Schemas must reflect exact invariants rather than applying rules mechanically.

**Caution:** Database constraints do not replace authorization checks or full state-transition semantics. A database may not know that a refund requires prior reconciliation or that a customer may book at most three tickets per event category.

### 6.4. When Invariants Span Multiple Rows

For example, “reserved seats at an event must not exceed total capacity” may require summing multiple rows. Running `SELECT SUM` followed by `INSERT` under weak isolation can produce write skew or phantoms, depending on the database.

Options:
- A counter/aggregate row owning the cap with conditional updates.
- Appropriate locking on the deciding aggregate and data range.
- `SERIALIZABLE` transactions with retries on serialization failure.
- Pre-allocated quotas or specific seat records with unique keys.
- A single-writer process serializing commands per key, if availability and throughput allow.

Which option is correct depends on engine, isolation level, read/write patterns, and crash tolerance. **Never assume `@Transactional` alone eliminates all race conditions.**

## 7. Transactions, Isolation, and Aggregate Scope

### 7.1. Enforce Constraints at the Smallest Sufficient Scope

In domain-driven design, an **aggregate** defines the boundary of invariants enforced within a single transaction. For instance, `Reservation` can protect the reservation lifecycle while `InventoryStock` protects available counts. Choose aggregates based on what must remain immediately consistent—not merely foreign-key relationships.

There is no rule that “every service is one transaction across all data” or “every aggregate must be one table.” One service can contain multiple aggregates and multiple local transactions.

### 7.2. Isolation Levels Solve Different Anomalies

- **Read committed:** prevents reading uncommitted data; does not automatically prevent all lost updates or check-then-act races.
- **Repeatable read:** holds a stable snapshot for a transaction per datastore mechanics; do not assume all forms of write skew are prevented.
- **Serializable:** committed transactions correspond to a valid serial schedule; may abort a competing transaction and require retrying.

Exact behaviors of repeatable read, row locks, and serialization failures differ across PostgreSQL, MySQL/InnoDB, and other engines. Verify against your real datastore rather than picking an isolation enum blindly in an annotation.

### 7.3. Optimistic Locking

When contention is low, maintain a version:

~~~sql
UPDATE orders
SET status = :newStatus,
    version = version + 1
WHERE order_id = :orderId
  AND version = :expectedVersion
  AND status = :expectedStatus;
~~~

If 0 rows update, the caller must not pretend the transition succeeded. The service can re-read, report a conflict, or evaluate a retry depending on business rules.

Optimistic locking detects unexpected changes between read and write. It does not replace defining **valid state transitions**.

### 7.4. Pessimistic Locking

Row or range locks fit when contention is high and the decision scope is small. The trade-off is lock wait time, deadlocks, and reduced throughput. Keep transactions short; avoid network calls or waiting on user input while holding database locks.

Charging external payment providers generally should not occur inside a database transaction holding locks, because networks can stall or return ambiguous results.

## 8. Java/Spring Example: Enforcing Checks in the Right Place

Suppose Inventory owns reservable stock. The execution path spans controller → application service → repository/domain → transaction.

### 8.1. Checking at the API Boundary

~~~java
public record ReserveStockRequest(
    @NotBlank String orderId,
    @NotBlank String sku,
    @Positive int quantity
) {}
~~~

Bean Validation checks structure and simple numeric bounds. It does not know current available stock, whether the order is eligible to reserve, or whether this request was already processed.

### 8.2. Application Service Protects Intent and Preconditions

The code below is **Spring-structured Java pseudocode** illustrating responsibilities, not a complete runnable application:

~~~java
@Service
public class InventoryReservationService {

    private final StockRepository stockRepository;
    private final ReservationRepository reservationRepository;
    private final OutboxRepository outboxRepository;

    @Transactional
    public ReserveResult reserve(
            AuthenticatedCaller caller,
            ReserveCommand command) {

        // Verify caller permissions for tenant/order/scope.
        authorization.requireCanReserve(caller, command);

        // Check duplicate command via business key or idempotency key.
        // A datastore UNIQUE constraint is still required for concurrent requests.
        Optional<Reservation> prior =
            reservationRepository.findByRequestKey(command.requestKey());

        if (prior.isPresent()) {
            return ReserveResult.from(prior.get());
        }

        int updated = stockRepository.reserveIfAvailable(
            caller.tenantId(),
            command.sku(),
            command.quantity()
        );

        if (updated != 1) {
            throw new InsufficientStockException(command.sku());
        }

        Reservation reservation = reservationRepository.insert(
            caller.tenantId(),
            command.orderId(),
            command.sku(),
            command.quantity(),
            command.requestKey()
        );

        outboxRepository.append(
            InventoryReservedEvent.from(reservation)
        );

        return ReserveResult.from(reservation);
    }
}
~~~

This pseudocode illustrates the flow; safe deployment also requires:
- Repository executing the conditional stock update via **one atomic SQL statement** or equivalent.
- A `UNIQUE` constraint scoped to `requestKey`/tenant to arbitrate concurrent requests.
- Distinguishing unique conflicts caused by **the same intent** from reused `requestKey`s with different payloads; never return success for two distinct intents.
- Rolling back stock changes if inserting the reservation fails inside the transaction.
- Bounded handling of database serialization failures, timeouts, and retries at the proper layer.
- Publishing events to the broker afterward via the outbox; never call the broker directly expecting atomicity with the DB commit.
- Avoiding network calls to Payment or Order while holding locks in Inventory's transaction.

### 8.3. One Simple Constraint, Two Concurrent Requests

Suppose `available = 1` and two commands with distinct `requestKey`s each ask for `1`:
- Both start nearly simultaneously.
- The database's conditional operation allows at most one command to decrement `available` from 1 to 0.
- The other command receives 0 updated rows or a datastore conflict.
- Business outcome: one reservation is confirmed; the other is rejected or asked to retry under published policy.

Only one thing matters: **the invariant still holds under concurrent arrival**. Verify this under real contention rather than inferring it from sequential unit tests.

## 9. State Machines: Constraints on State Transitions

Not all invariants are arithmetic. Many capabilities must constrain state transitions.

Example `Order`:

    DRAFT  ------submit------> PENDING
    PENDING ----confirm-----> CONFIRMED
    PENDING ----cancel------> CANCELLED
    CONFIRMED --ship-------> SHIPPED
    CONFIRMED --cancel?----> Per dedicated business policy
    CANCELLED --confirm----> REJECTED

Do not expose a generic `PATCH status` for all consumers. The service owning `Order` must define commands, transition guards, and the side effects of each step.

Example statement:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = :orderId
  AND status = 'PENDING'
  AND version = :expectedVersion;
~~~

If `PaymentSucceeded` arrives after the order already transitioned to `CANCELLED`, Order must not blindly update to `CONFIRMED`. It must handle it per policy: reject the transition, initiate a refund, or open an investigation workflow.

### 9.1. Terminal States and Delayed Events

A service might receive:
1. `PaymentSucceeded` for attempt A.
2. `OrderCancelled` due to expiration.
3. Replayed or late `PaymentSucceeded`.

The final state must be decided by **Order's state machine**, correlated with the right `paymentAttempt`, version, and business policy. Never simply let the last-arriving event dictate authoritative state.

### 9.2. Time Is Also Business Data

A rule like “cancellable within 15 minutes” must clarify:
- 15 minutes counted from which timestamp?
- Measured by authoritative server time or client time?
- If submitted before the deadline yet processed afterward, which timestamp governs?
- When a transaction spans time, at which decision point is the deadline evaluated?
- How is clock skew across services handled?

The owning service must define and enforce time rules—never trust a client-supplied timestamp as the sole condition.

## 10. Authorization Must Also Be Checked at the Authoritative Owner

### 10.1. Authenticating the Caller Does Not Equal Permission to Act

The gateway can verify a valid JWT. Yet a valid token does not prove the user may refund an arbitrary `paymentId` or read another tenant's order.

Payment must still verify:
- Caller/actor holds the right role and scope.
- Target resource belongs to an authorized tenant/owner.
- Current transaction state permits the action.
- Refund amount, reason, and thresholds are valid.
- Required business approvals exist if policy demands them.

### 10.2. Preventing Tenant Scope Mix-Ups

All critical lookups and writes should filter by verified tenant scope rather than resource ID alone:

~~~sql
SELECT status, amount_minor
FROM payments
WHERE tenant_id = :authenticatedTenantId
  AND payment_id = :paymentId;
~~~

Include tenant/owner predicates on `UPDATE` statements as well. Querying by `paymentId` alone and assuming `tenantId` was already validated at the API layer leaves internal entry points exposed to vulnerabilities.

Never trust an arbitrary `tenantId` in the request body when tenant identity comes from verified credentials or authenticated context. Object-scope checks belong **on the same decision path** as the mutation.

### 10.3. Calling-Service Permissions

When Order calls Payment, Payment must verify the calling service's identity and command permissions. If actions occur on behalf of a user, define clear delegation policies for forwarding user identity and authorization evidence. Being an internal service does not make every payment command valid.

A service might have permission to “charge for an `orderId`” without permission to call “arbitrary refund” just because both sit on the internal network.

## 11. Idempotency: Same Intent Produces Only the Appropriate Effect

### 11.1. When a Request Times Out

A client sends `ChargePayment` and receives no response. It cannot conclude no charge happened; the provider may have accepted it while the response dropped.

If the client retries with a brand-new key, Payment risks creating a second charge. Payment's ownership includes identifying **the same business intent** and letting clients query the outcome.

Contracts usually need:
- Clearly scoped idempotency keys (caller, tenant, command type, resource).
- Same key + same valid request returns the recorded outcome or in-progress status.
- Same key + different payload returns a conflict per policy.
- Key retention window and how to look up results afterward.
- A unique constraint on request keys plus handling for concurrent identical requests.
- Passing an appropriate identifier to external providers when supported.

### 11.2. Idempotent Does Not Mean Every Retry Is Safe

A `GET` API is idempotent regarding mutations yet may return fresher data. A `ReserveStock` command can be idempotent when using a `requestKey`. Yet retrying with a **different key** will create a new reservation.

If a worker receives `OrderConfirmed` again, it must avoid sending the same email repeatedly within provider capabilities and policies. Sending emails outside a local DB transaction has different deduplication constraints than database updates.

### 11.3. Event Consumers Must Tolerate At-Least-Once Delivery

A transactional consumer pattern:

~~~text
receive(event)
begin transaction
  if processed_events.contains(event.eventId):
      commit
      ack
      return

  validate event and business transition
  update local projection/state
  insert processed_events(event.eventId)
commit
ack
~~~

A `UNIQUE` constraint is required so two concurrent consumers cannot apply the effect and both insert `eventId`. For versioned events, also define handling for out-of-order arrivals and missing versions.

Recording processing and updating local state should share one local transaction when possible. If the effect calls an external API, add idempotency keys and external reconciliation because the local transaction does not cover the remote call.

## 12. Cross-Service Constraints: No Default Shared Transaction

An order-checkout workflow spans multiple capabilities:
- Inventory reserves stock.
- Payment captures funds.
- Order confirms the order.
- Notification sends confirmation.

Each service owns its data and local constraints. A command from Order grants neither Payment permission to bypass capture rules nor Inventory permission to decrement stock past zero.

### 12.1. Separating Local Invariants from Process Completion Criteria

**Local invariant:** “Inventory never allocates beyond available stock.” Enforced at Inventory when executing `ReserveStock`.

**Process completion criterion:** “Confirm Order only once stock is reserved and Payment succeeds.” Order can own the workflow state machine; it acts on authoritative evidence from Inventory and Payment without directly altering their tables.

Diagram:

    Order: PENDING_STOCK
        |
        | ReserveStock command
        v
    Inventory: check + commit reservation
        |
        | InventoryReserved event/result
        v
    Order: PENDING_PAYMENT
        |
        | ChargePayment command
        v
    Payment: check + commit payment state
        |
        | PaymentCaptured event/result
        v
    Order: CONFIRMED

This flow is illustrative. Real systems must also handle uncertain transactions, expiring reservations, concurrent cancellations, and refund obligations.

### 12.2. Slow Results Do Not Justify Dropping Constraints

Order may wait seconds for `PaymentSucceeded`. Slowness does not mean Payment failed; a timeout only means no result arrived within the observation window. Order should enter `PENDING_VERIFICATION` or equivalent, poll status, and apply timeout policies.

If an order expires right before Payment confirms, clear rules must govern extension, cancellation, refund, or manual review. Neither service may invent rules on behalf of the other owner.

### 12.3. Sagas and Compensation

A saga coordinates multiple local transactions using orchestration or choreography. If Payment fails after Inventory reserved stock, Order asks Inventory to release the reservation.

**Releasing** must be a validated command inside Inventory:
- Does the reservation belong to this Order?
- Does current state allow releasing?
- If already released, will repeating the request increment stock a second time?
- If the reservation already expired or was consumed, what action is allowed?

Inventory must never blindly “add quantity back” on any `ReleaseRequested` event. Every impactful transition must protect local invariants.

### 12.4. When an Invariant Truly Spans Multiple Domains

Not every rule fits neatly inside one service. For instance, “Never ship unless payment criteria are met and credit limits are respected” may require evidence from Payment, Credit, and Shipping.

Options:
1. **Designate one deciding owner** that issues shipping commands based on authoritative confirmations.
2. **Issue reservation/authorization tokens** with expiration, scope, and verifiability.
3. **Co-locate data that always requires atomic transactions** inside one boundary when business rules justify it.
4. **Accept pending states and compensation** when immediate cross-boundary atomicity is impossible.

Clarify limits: who has authority to certify eligibility, how long the proof remains valid, and what happens if proof expires. Never assume an ACID transaction spans every service simply because a workflow calls APIs sequentially.

## 13. Outbox and Event-Related Constraints

A common bug:

~~~text
1. Commit status = CONFIRMED in Order DB
2. Publish OrderConfirmed to broker
~~~

If the app crashes between steps, the order is confirmed yet consumers miss the event. Reversing the order to publish before committing risks announcing a state that later rolls back.

**Transactional outbox** records the state change and the intent to publish inside the same local transaction:

~~~text
begin transaction
  verify Order state and business evidence
  UPDATE Order to CONFIRMED if valid
  INSERT Outbox(eventId, type=OrderConfirmed, payload, version)
commit

publisher: read Outbox -> publish to broker -> mark sent
~~~

Redelivery can still occur if the publisher crashes after broker ACK and before marking sent. Consumers therefore still need idempotency, version guards, and replay handling.

Outbox protects the link between **local state and publish intent**; it does not make all consumers apply updates in one transaction or guarantee fixed convergence times.

### 13.1. Event-Driven State Must Have an Authoritative Source

Notification Service consuming `OrderConfirmed` can send an email. It must never emit `OrderConfirmed` itself just because an email went out. Likewise, a reporting consumer must never alter Payment to `CAPTURED` merely because it saw a snapshot with `paid=true`.

Events should express facts decided and published by the authoritative owner. Consumers apply effects **strictly within their own area of responsibility**.

## 14. References, Copies, and Stale Data

### 14.1. External Dependencies Can Change

Order may reference `customerId`, `skuId`, and `priceQuoteId`. At order creation, Order checks whether those references are valid under business rules. Yet source data can change immediately after that check.

To protect outcomes:
- Use quotes or reservations carrying IDs, versions, and validity deadlines.
- Store snapshots of historical facts, such as unit price at checkout.
- Enforce conditions at the authoritative source rather than deciding from a stale `GET`.
- If cross-domain mutations are allowed, define expiration/revocation rules in contracts and state machines.

### 14.2. Snapshots Differ from Current Data

An order locks in a unit price of 100,000 VND. Afterward, Pricing updates the current price to 110,000 VND. Order retains the 100,000 snapshot because that is the historical truth of the placed order; Pricing still owns active pricing rules for new purchases.

Never use Order's 100,000 snapshot to quote new orders, and never retroactively rewrite historical invoices whenever current catalog prices change.

### 14.3. Read Projections Do Not Make Decisions

A page showing “2 seats left” may come from a cache refreshed every few seconds. It works well for display alongside a notice that “availability may change.” Yet `ReserveSeat` must still check and write atomically inside Reservation/Inventory.

**Rule:** If data may be stale or replicated, use it for decisions only when business risk and contracts explicitly permit it. For hard invariants, rely on the authoritative source or an explicitly issued allocation right.

## 15. Hard Constraints, Soft Constraints, and Post-Checks

Not every condition needs to reject a request synchronously.

### 15.1. Hard Constraints

Conditions that must never be violated when accepting an action, for example:
- Never allocate the same `seatId` to two active reservations.
- Never record refunds exceeding refundable totals.
- Never let a suspended account self-transition to `ACTIVE` via an unauthorized API.
- Never confirm a command with an invalid signature or missing permissions.

Protect these at the owning service and its authoritative write store.

### 15.2. Soft Constraints or Operational Targets

Examples:
- Send confirmation email within one minute of order placement.
- Update dashboards within a few seconds.
- Award loyalty points after receiving payment events.
- Product recommendations reflecting recent catalog updates.

These can run asynchronously under SLOs, retries, and compensating actions. The service still owns reliability, lag measurement, and recovery when workflows stall.

### 15.3. Post-Checks Cannot Fix Every Violation

A report detecting 100 oversold tickets after customers already paid cannot replace reservation guards at ticket issuance. Reconciliation is valuable for catching incidents and recovering, yet unsuitable as the **sole safeguard** for unbreakable invariants.

Conversely, visit statistics aggregated with a 10-second lag are acceptable if the business never relies on those counts for access control or billing.

## 16. Error Codes and Accountable Responses

The owning service must distinguish **rule-based rejections** from **technical errors**.

| Outcome | Example | Caller Action |
|---|---|---|
| Validation error | `Quantity = -1` | Fix input data |
| Authorization denied | Cannot cancel someone else's order | Do not auto-retry; resolve permissions |
| Business rejection | Out of stock, over limit | Report valid business outcome |
| Optimistic conflict | Version changed | Re-read and decide whether to retry |
| Duplicate accepted | Request key already processed with same payload | Receive prior result/status |
| Duplicate conflict | Same key with different payload | Handle key-misuse error |
| Temporary unavailable | DB/broker unavailable | Retry with backoff when safe |
| Outcome unknown | Payment timed out after provider may have succeeded | Query status, reconcile, avoid creating a new charge |

Returning “Internal Server Error” for every case prevents callers from reacting safely and risks dangerous retries. Conversely, exposing raw SQL constraints or internal table names offers no contract value and leaks internal structure.

### 16.1. Never Treat Timeouts as Proof of Failure

A network command may have succeeded on the provider side even though the caller saw no reply. That is why Payment and Reservation need lookup IDs, idempotency, and intermediate states. “Unknown” is a legitimate outcome in distributed systems—never silently convert it into a failure to trigger an uncontrolled new command.

## 17. Tests Proving Constraints Are Enforced

Tests should target behaviors capable of violating invariants, not merely verify that a method calls a validation helper.

### 17.1. Unit Tests of Domain Rules

Examples:
- Disallow transitioning `Order` from `CANCELLED` to `CONFIRMED`.
- Disallow creating a reservation with `quantity <= 0`.
- Disallow refunding beyond the captured amount after accounting for prior refunds.
- Disallow binding the same idempotency key to two distinct payloads per policy.

Unit tests verify domain decisions across many states, yet they **do not prove** safety under concurrent contention.

### 17.2. Integration Tests Against a Real Datastore

Key scenario for Inventory: start with `available=1` and launch two concurrent `ReserveStock(1)` transactions with distinct keys. Expect one command accepted and one rejected or handled per contract; `available` never goes negative and `reserved` matches precisely.

Run against the **real database engine and isolation level**. H2 or mocked repositories can behave differently on locking, isolation, or unique constraints than production PostgreSQL/MySQL.

### 17.3. Replay and Crash Tests

- Send the same command twice sequentially and concurrently.
- Publisher crashes after commit, before publishing.
- Publisher publishes successfully, then crashes before marking the outbox.
- Consumer applies changes, crashes before ACK, and receives the message again.
- Event version 8 arrives before version 7.
- User switches tenant or loses permissions between UI display and command submission.
- `CancelOrder` and `ConfirmOrder` arrive concurrently.
- A refund request times out after the provider executed the effect.

Every scenario must assert **measurable invariants**. Never declare a test passing solely because the API returned HTTP `200`; inspect authoritative state, external side-effect counts, outbox rows, idempotency records, and business conditions.

### 17.4. Contract Tests

Consumer-driven contract tests can verify:
- Provider rejects `ReserveStock` on insufficient stock per the error contract.
- Repeated commands with the same key create no new reservation.
- Responses and events match published fields, enums, and semantics.
- Older consumers keep working during new-version rollouts.

Contract tests never replace transaction, concurrency, resource-security, or workflow-liveness tests.

## 18. Observing and Operating Rejected Constraints

A system may legitimately reject many commands due to sold-out stock. Do not treat every business rejection as a system outage. Still, unusual rejection spikes may signal data or UX issues.

Metrics to consider:
- Commands accepted/rejected grouped by business reason.
- Concurrency conflicts, optimistic lock failures, and transaction retries.
- Idempotency hits, key conflicts, and duplicate event rates.
- Transaction deadlocks/serialization failures and lock wait times.
- Orders stuck in `PENDING` past deadlines and counts needing reconciliation.
- Invariant violations caught by periodic integrity audits (target: zero for hard constraints).
- Command latency, dependency errors, outbox backlog, and consumer lag.
- Forbidden/tenant-mismatch rates; unauthorized access detection per security policy.

**Interpreting signals:** A spike in `INSUFFICIENT_STOCK` during a flash ticket sale is expected behavior under scarce capacity. By contrast, negative inventory or two active reservations for the same `seatId` indicates an unprotected invariant.

Alerts should reflect **impact and expected thresholds**, avoiding paging on every routine business rejection.

## 19. Common Architectural Mistakes

**Mistake 1 — Checking only in the frontend.** Users can call APIs directly, or values can change after the initial `GET`. The owning service must re-check at write time.

**Mistake 2 — Letting the gateway decide on behalf of the service.** Gateways authenticate tokens yet typically lack full data and rules to approve refunds, seat allocations, or order transitions.

**Mistake 3 — `SELECT` followed by unconditional `UPDATE`.** Two transactions can both read stale state and both succeed. Use atomic updates, concurrency control, or proper isolation.

**Mistake 4 — Assuming `@Transactional` means “no races possible.”** Transactions alone do not specify isolation levels or invariants. Inspect `WHERE` clauses, locks, unique constraints, and competing transactions.

**Mistake 5 — Another service updating the owner's table directly.** Order running `UPDATE inventory_stock` bypasses policies and breaks migration autonomy. Interactions must go through authoritative commands, APIs, or events.

**Mistake 6 — Domain checks only in code without storage constraints.** Under concurrency or alternate internal jobs, invalid states can still be written. Add `UNIQUE`/`CHECK`/`FOREIGN KEY`/conditional writes where appropriate and enforce aligned policies.

**Mistake 7 — Using a read model to authorize transactions.** Stale projections lead to decisions on outdated facts. Route decisions to authoritative sources or explicitly granted allocations.

**Mistake 8 — Confusing “event received” with “decision approved.”** Consumers must never invent a business state transition solely because an event mentions a status keyword.

**Mistake 9 — Blindly retrying all errors.** A timed-out payment command might have succeeded. Retrying with a new key risks duplicate effects. Tailor retry policies to error classes and idempotency.

**Mistake 10 — Compensating with blind inverse writes.** Running `ReleaseStock` twice could double stock; repeating a refund could over-refund. Compensating actions must be owner-validated commands.

**Mistake 11 — Treating client timestamps as truth.** Clients may have skewed clocks or tamper with values; time rules require authoritative clocks and clear policies.

**Mistake 12 — One owner for “anything sharing a name.”** “Current price” belongs to Pricing, while “locked order unit price” belongs to Order. Those are two distinct temporal facts, not two writers sharing one column.

## 20. Design Checklist for a New Command

When adding an impactful command, provide concrete answers for:

1. **Owner:** Which service has authority to accept/reject? Who owns incidents?
2. **Invariants:** State rules as testable assertions; scoped by tenant, user, item, or aggregate?
3. **Authoritative data:** Where does it live? Are any caches/projections wrongly used in decision conditions?
4. **Authorization:** Where are caller/actor/tenant/resource verified? Can internal paths bypass checks?
5. **Atomicity:** Which checks and writes require one transaction? Which isolation/locks/unique constraints guard them?
6. **Concurrency:** Could two distinct concurrent commands both be wrongly accepted?
7. **Duplicates:** Does retrying the same command add extra effects? How long are idempotency keys retained?
8. **State:** Which transitions are valid? How are late events handled?
9. **Cross-service:** Which outcomes depend on other services? Are timeouts, unknown outcomes, and sagas addressed?
10. **Contract:** Do error codes and outcomes clearly distinguish business rejections from transient errors?
11. **Audit:** Must audit records and events/outbox commit alongside state updates?
12. **Verification:** Which tests prove invariants hold under contention, retries, crashes, and permission changes?

This checklist guides design prior to coding. Not every operation needs Payment-level rigor; strictness scales with the impact of the action.

## 21. Practice Exercise: Paid Class Seat Reservation

An online learning platform sells 30 seats for a class. Components:
- **Enrollment:** Registration and seat reservation.
- **Billing:** Fee calculation, payment capture, and refunds.
- **CourseCatalog:** Displays class details, start date, and estimated remaining seats.
- **Notification:** Sends confirmation emails.

Illustrative scenario:
- Enrollment currently records 29 active seats.
- Two learners submit registrations nearly simultaneously.
- Catalog caches remaining seat counts for 20 seconds.
- Billing provider can time out even after capturing funds.
- The queue can redeliver `PaymentCaptured` events.
- A cancellation request can arrive concurrently with a successful payment event.

### Tasks

1. Write three invariants for Enrollment and two invariants for Billing. Distinguish hard constraints from conditions handled asynchronously afterward.
2. Who holds authority to decide “admitted to class” and “payment captured”? Why must Catalog's cache never confirm a seat?
3. Design a `ReserveSeat` command with `requestId`/idempotency key, class, learner, and tenant. List the checks the owner must enforce itself.
4. Propose a database mechanism preventing two competing requests from both claiming the 30th seat. Specify how updated row counts/constraints are checked.
5. Describe a minimal state machine with `PENDING_SEAT`, `SEAT_RESERVED`, `PENDING_PAYMENT`, `ENROLLED`, `CANCELLED`, `REVIEW_REQUIRED` and forbidden transitions.
6. When Payment times out, what status should Enrollment record and what information is needed for reconciliation?
7. When `PaymentCaptured` arrives twice, who is responsible for blocking duplicate confirmations and duplicate notifications?
8. Write three integration tests: race for the final seat, retrying the same command, and concurrent cancellation vs. payment outcome.
9. Name at least two metrics and one alert demonstrating the system enforces its constraints.

### Design Hints

One clean design gives Enrollment ownership of seat counts and enrollment state, and Billing ownership of charge and refund validity. Enrollment handles seat reservation via atomic conditional updates and unique constraints; Billing uses `paymentAttemptId` with idempotency to prevent double charges; Enrollment marks `ENROLLED` only when seat reservation and payment conditions hold. Catalog is a display source that may lag, and Notification handles delivery only. When payment outcome is uncertain, never issue a second charge or assume failure; use a verification-pending state and reconcile.

## 22. Architecture Decision Record (ADR) Template

~~~text
ADR: Mandatory Constraints at <service / command>

Date, owner, and reviewers:
Business goal:
Final deciding service:
Related commands and authorized actors:
Authoritative data and tenant scope:
Hard invariants (written as testable statements):
Conditions acceptable for asynchronous processing:
Checks at client/gateway and rationale:
Enforcement at owner:
  - Transaction and isolation:
  - Locks / conditional updates / unique constraints:
  - State machine / versioning:
  - Authorization:
Idempotency, retries, and unknown outcomes:
Cross-service contracts:
Outbox, events, and consumer duplicate handling:
Behavior on conflicts, timeouts, dependency failures:
Concurrency/crash test evidence:
Metrics, audits, alerts, and reconciliation:
Alternatives considered and costs:
Re-evaluation triggers:
~~~

## 23. Takeaways for Microservices Design

- **Whichever service owns the decision must enforce its constraints**, even if clients and upstream services already pre-checked them.
- **Tie checks to the mutation operation**, otherwise timing, concurrency, or stale reads can break correctness.
- **Database constraints, transactions, and concurrency control** are tools for protecting rules; each has its own scope and limitations.
- **Business invariants and authorization** must never be outsourced entirely to clients, gateways, caches, or consumers.
- **Semantically clear commands** let services control behavior, state, and errors; arbitrary column-editing APIs weaken boundaries.
- **Retries, duplicates, delayed events, and unknown outcomes** are normal in distributed systems; design idempotency and state machines from day one.
- **Cross-service flows must distinguish local decisions from overall workflow coordination.** The workflow owner coordinates outcomes without usurping another owner's authority.
- **Invariants are proven through behavior under failure and contention**, plus post-deployment monitoring and reconciliation—not by service diagrams alone.
