# Resource Reservations, Expiration, and Final Confirmation

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Distributed Transactions  
> **Context:** Inventory, event seats, booking slots, promotional quotas, and finite resources held temporarily across multiple services.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish reservations/holds from database locks, leases, commits, releases, cancellations, and compensations.
- Explain why allocating finite resources needs a temporary reservation step when checkout/payment spans multiple requests and services.
- Design `ACTIVE`, `CONFIRMED`, `RELEASED`, and `EXPIRED` states, transition preconditions, and terminal states.
- Enforce no-overselling invariants using transactions, conditional `UPDATE`s, uniqueness, version/row locks, and idempotency.
- Handle races between confirm and expiry, late payment callbacks, same-operation retries, duplicate messages, and service restarts.
- Define authoritative time sources, `expiresAt`, TTLs, extensions, reservation cleanup policies, and cleanup lag.
- Place reserve/confirm/cancel inside Saga or TCC workflows with clear business ownership, without conflating them with 2PC ACID.
- Use transactional outbox, stateful coordinators, bounded retries, and reconciliation to reach a final outcome despite transport timeouts.
- Propose appropriate APIs, Java/Spring Boot implementations, race/fault-injection tests, metrics, and operational runbooks.

## 2. Scenario: only one seat left

A ticketing platform has only seat `S-12` remaining. Customer A and Customer B start checkout simultaneously:

~~~text
Customer A                 Customer B
  |                          |
  +----- request S-12 -------+
             |
             v
        Checkout / Order
             |
             v
        Seat Service
        capacity(S-12)=1
~~~

If the application simply checks `available=true` and sends both customers to the payment gateway, both customers can pay before the system notices only one seat exists. Holding a database lock while users enter card details stretches transactions and causes contention. Storing "holds" in an in-memory `Map` on one replica leaves other replicas blind, and restarts wipe out holds.

The standard solution is creating a **time-bounded business reservation**:

~~~text
1. Seat Service atomically checks and reserves the seat.
2. Returns reservationId, expiresAt, state=ACTIVE.
3. Customer proceeds through payment/verification steps.
4. When conditions are satisfied, the coordinator sends Confirm.
5. Seat Service confirms if the reservation is still ACTIVE and unexpired.
6. If the customer abandons or time runs out, the service moves to EXPIRED and releases the seat.
7. If payment outcome is ambiguous, the service reconciles rather than guessing.
~~~

**Key point:** a reservation is a durable business entity with explicit state and expiration; it is not a database transaction kept open across customer checkout.

### 2.1. Similar problems

- Holding three units of a SKU for 10 minutes.
- Booking hotel rooms, consultation slots, or medical appointments.
- Holding voucher quotas during a promotional window.
- Reserving GPU/CPU units for an upcoming workload.
- Payment gateway authorization holds prior to capture; however, monetary semantics differ from inventory holds and must follow provider contracts.

Different reservation types vary in TTL, extension limits, financial risk, and confirmation rules. Do not apply a single policy uniformly across unrelated domains.

## 3. Concepts to keep distinct

| Concept | Meaning | Lifespan / Characteristics |
| --- | --- | --- |
| **Reservation / hold** | Temporary allocation right for a logical operation | Seconds/minutes/hours, backed by reservation record and `expiresAt` |
| **Database row lock** | Prevents concurrent transactions from mutating the same row during a transaction | Typically brief; released at commit/rollback |
| **Lease** | Exclusive usage right for a bounded window, renewable | Needs owner, deadline, sometimes fencing tokens |
| **Business confirm / commit** | Converts a temporary hold into a final allocation | Governed by the domain owner's invariants |
| **Release** | Returns unconfirmed resources to the available pool | Can result from cancel or expiry |
| **Expire** | Loss of right to use/confirm once past deadline | Independent of whether a cleanup worker has run yet |
| **Compensate** | Performs a compensating action for a side effect already completed in another service | May trigger refund, void, or allocation cancellation |
| **Reconcile** | Queries/cross-checks authoritative data when services disagree or outcomes are unclear | May be automated or require intervention |

### 3.1. Do not confuse database transactions with multi-minute reservations

A local database transaction stays short—just long enough to reserve capacity and `INSERT` the reservation. After commit, subsequent requests rely on `reservationId` and persisted state. Never keep row locks, connections, or transactions open waiting for user payment.

### 3.2. Domain-specific hold rules

Exclusive seat holds have the invariant: one seat has at most one confirmed owner. Warehouse SKU holds have a quantity invariant: `held + allocated <= capacity`. GPU slot holds may involve generations/fencing and preemption. Payment authorization holds follow expiration and void rules set by the payment processor.

**Reservation is only a mental framework; exact business rules must be specified per owner.**

## 4. Who owns the reservation?

The service owning the resource must decide **how much can be held and who can confirm**.

| Resource | Data Owner | Invariant |
| --- | --- | --- |
| SKU/stock | Inventory Service | Never allocate beyond allowed stock |
| Seat | Ticket/Seat Service | Never sell the same seat to two orders |
| Delivery slot | Delivery Capacity Service | Never book beyond delivery slot limits |
| Voucher quota | Promotion Service | Never issue vouchers past campaign budget |
| Hotel room/dates | Booking Service | Never double-book exclusive rooms/nights |
| Payment authorization | Payment Service/provider | Never authorize/capture the same logical payment twice |

Order Service may orchestrate checkout, but it must never directly mutate Inventory's stock tables when Inventory owns them. Each resource owner enforces its own transactions and constraints.

~~~text
Client
  |
  v
Order Service / Saga Coordinator
  |---- Reserve(resource, quantity) ----> Inventory Owner
  |---- Authorize(payment) -------------> Payment Owner
  |---- Confirm(reservationId) ---------> Inventory Owner
  |---- Mark Order Final locally -------> Order Database
  +---- Publish domain events ----------> Fulfillment
~~~

There is no ACID transaction spanning this entire diagram by default. That is why the coordinator needs state, idempotency, and compensation.

### 4.1. Correlation IDs

~~~text
orderId       = ord-101
sagaId        = saga-101
reservationId = res-772
paymentOpId   = pay-op-901
reserveKey    = ord-101-reserve-v1
confirmKey    = ord-101-confirm-v1
~~~

Each ID serves a distinct meaning. The reservation owner creates `reservationId`; Order holds `sagaId`; Payment tracks its own operation ID. Never overload one meaningless string across all scopes. Never treat a correlation ID as proof of authorization.

## 5. Data model for a reservation

Minimum fields:

~~~text
reservationId
resourceId
resourceType
tenantId
ownerOrderId
quantity
state
createdAt
expiresAt
updatedAt
confirmedAt?
releasedAt?
version
reserveIdempotencyKey
confirmOperationId?
reason?
~~~

Depending on the domain, add locked-in price, sales channel, warehouse, variant, and correlation metadata. Do not store unnecessary sensitive data. Maintain retention/audits for terminal records long enough to handle late retries and reconciliation.

### 5.1. One record cannot represent the entire workflow

Inventory's reservation is not a complete copy of Payment or Order. If Payment succeeds after Inventory `EXPIRED`, each service keeps its own history; Order/Saga aggregates and decides compensation.

### 5.2. Resource IDs are not display codes

A SKU variant, `seatId`, and `productId` may differ. Never assume `productId = inventorySku`. Reserve APIs should accept owner-published IDs or perform proper mapping, checking tenant/warehouse as needed.

## 6. State machine and terminal states

~~~text
                   request
                      |
                      v
                +-----------+
                |  RESERVE  |
                +-----+-----+
                 /         \
         no capacity      granted
              |             |
              v             v
           REJECTED        ACTIVE
                           / | \
                    confirm |  \ cancel
                      |     |   \
                      v     v    v
                 CONFIRMED EXPIRED RELEASED
~~~

`ACTIVE` is a persisted hold. `CONFIRMED`, `EXPIRED`, and `RELEASED` are typically **terminal states of the reservation**. After `CONFIRMED`, returns or ticket cancellations belong to a separate cancel/refund workflow; never silently revert `CONFIRMED` back to `ACTIVE`.

### 6.1. State transition table

| Old State | Command | Precondition | New State | Effect |
| --- | --- | --- | --- | --- |
| None | Reserve | Capacity available, valid key | `ACTIVE` | Increment held |
| None | Reserve | Insufficient capacity | `REJECTED`/error | No hold created |
| `ACTIVE` | Confirm | Unexpired, matching operation/owner | `CONFIRMED` | Held → Allocated |
| `ACTIVE` | Release | Authorized, not terminal | `RELEASED` | Decrement held |
| `ACTIVE` | Expire | Deadline reached | `EXPIRED` | Decrement held |
| `ACTIVE` | Extend | Unexpired, authorized, within policy | `ACTIVE` | Advance `expiresAt`/version |
| `CONFIRMED` | Duplicate Confirm | Same logical operation | `CONFIRMED` | Return stored outcome, no double write |
| `EXPIRED` | Confirm | Regardless of late callback | `EXPIRED` | Must not reallocate old resource |
| `RELEASED` | Confirm | Already released | `RELEASED` | Must not confirm |
| `CONFIRMED` | Release | Per contract | Usually needs cancel workflow | Never simply decrement held |

### 6.2. One terminal transition must win

If Confirm and Expire both observe `ACTIVE`, only one may transition to a terminal state and update capacity. Enforce this in the local transaction at the data owner, not in application memory. When events redeliver, terminal transitions never fire twice.

### 6.3. Intermediate states

Some workflows need `CONFIRMING` or `PROCESSING` when confirmation involves non-instant work. Contracts must specify:

- Who owns the intermediate state?
- Does the intermediate state's deadline match `expiresAt`?
- If the process crashes, who resumes the operation?
- Does the caller receive 202 or a terminal result?
- Under what conditions can it be cancelled/recovered?

Avoid intermediate states without recovery processes, which leave holds dangling indefinitely.

## 7. Capacity invariant: never over-allocate

For quantitative resources:

~~~text
totalCapacity
heldCount
allocatedCount

available = totalCapacity - heldCount - allocatedCount

heldCount >= 0
allocatedCount >= 0
heldCount + allocatedCount <= totalCapacity
~~~

On `Reserve(quantity=q)`: `heldCount += q`. On `Confirm`: `heldCount -= q; allocatedCount += q`. On `Expire`/`Release`: `heldCount -= q`. Only one terminal transition applies per reservation; duplicate confirms never increment `allocatedCount` twice.

### 7.1. Example with `capacity=2`

~~~text
T0: total=2, held=0, allocated=0, available=2

A Reserves 1:
    held=1, allocated=0, available=1

B Reserves 1:
    held=2, allocated=0, available=0

C Reserves 1:
    rejected

A Confirms:
    held=1, allocated=1, available=0

B Expires:
    held=0, allocated=1, available=1
~~~

Request C can retry once B is released. Never consider capacity available simply because a client countdown hit zero if the consistent state transition has not committed yet.

### 7.2. Unconditional read–write race

~~~text
A reads available=1
B reads available=1
A INSERTS reservation ACTIVE q=1
B INSERTS reservation ACTIVE q=1
=> oversell
~~~

Both requests can hit different replicas. Use atomic conditional writes, row locks/versions, or datastore constraints at the owner.

### 7.3. Illustrative SQL

~~~sql
CREATE TABLE resource_capacity (
  resource_id VARCHAR(80) PRIMARY KEY,
  total_capacity BIGINT NOT NULL,
  held_count BIGINT NOT NULL DEFAULT 0,
  allocated_count BIGINT NOT NULL DEFAULT 0,
  CHECK (total_capacity >= 0),
  CHECK (held_count >= 0),
  CHECK (allocated_count >= 0),
  CHECK (held_count + allocated_count <= total_capacity)
);
~~~

Conditional `UPDATE`:

~~~sql
UPDATE resource_capacity
SET held_count = held_count + :qty
WHERE resource_id = :resource_id
  AND :qty > 0
  AND total_capacity - held_count - allocated_count >= :qty;
~~~

If `affectedRows=1`, the datastore granted the hold. If `affectedRows=0`, the service checks for missing resource, insufficient capacity, or invalid input per contract. **`UPDATE capacity` and `INSERT reservation` must share the same transaction.**

### 7.4. Reservation table

~~~sql
CREATE TABLE reservations (
  reservation_id VARCHAR(80) PRIMARY KEY,
  tenant_id VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(160) NOT NULL,
  owner_operation_id VARCHAR(80) NOT NULL,
  resource_id VARCHAR(80) NOT NULL,
  quantity BIGINT NOT NULL,
  state VARCHAR(24) NOT NULL,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
  version BIGINT NOT NULL DEFAULT 0,
  CHECK (quantity > 0),
  UNIQUE (tenant_id, idempotency_key)
);
~~~

This is an illustrative schema; syntax, isolation, and indexes depend on the database. Add indexes on `(state, expires_at)`, audit/retention policies, and concurrency-safe idempotency key checks.

## 8. Atomicity between reservations and counters

Anti-pattern:

~~~text
Transaction 1:
  UPDATE state ACTIVE → CONFIRMED
  COMMIT
Process crashes
Transaction 2:
  UPDATE held--, allocated++
  never happens
~~~

State and counters diverge. The cleanest design uses one local transaction:

~~~text
BEGIN
  lock reservation row
  verify current state, expiry, owner
  update reservation state
  update capacity counters
  insert outbox event
COMMIT
~~~

When locking multiple resource rows, lock in a deterministic order (e.g., ascending `resourceId`) to reduce deadlocks. On deadlock or rollback, retry with the same logical operation ID within bounded attempts.

### 8.1. Optimistic concurrency can be used

Example transition `ACTIVE` → `CONFIRMED`:

~~~sql
UPDATE reservations
SET state = 'CONFIRMED',
    version = version + 1
WHERE reservation_id = :id
  AND state = 'ACTIVE'
  AND version = :expected_version
  AND expires_at > CURRENT_TIMESTAMP;
~~~

If `affectedRows=0`, do not immediately assume expiry; the reservation might already be `CONFIRMED` by another retry, `RELEASED`, or modified version. Read the actual outcome. Counter updates must remain atomic with the state transition.

### 8.2. Row locks and time

You can use `SELECT ... FOR UPDATE` and read `CURRENT_TIMESTAMP`/database clock inside the transaction. Know exact timestamp semantics: some databases evaluate `CURRENT_TIMESTAMP` at transaction start, others offer statement-level variants. Verify actual database semantics when deadlines are strict.

### 8.3. Unique seat constraint instead of counters

For exclusive seats, a unique constraint can prevent two `CONFIRMED` bookings on the same seat, or a seat state/version row can be conditionally updated. Not every resource needs `held_count`; pick the model that proves the invariant most cleanly.

## 9. Expiration is a business rule

~~~text
createdAt = 09:00:00 UTC
expiresAt = 09:10:00 UTC
TTL = 10 minutes
~~~

Contracts must specify:

- Is Confirm allowed when `serverNow < expiresAt`, or `<=`?
- If a request arrives at 09:09:59 yet commits after 09:10, which wins?
- Does a delayed expiry worker leave the reservation valid?
- Can clients request custom TTLs? Up to what limit?
- Are extensions allowed, and how many times?
- If multiple resources have different TTLs, which deadline governs checkout?

A consistent policy is **only allowing `ACTIVE` → `CONFIRMED` when the owner's authoritative clock is before `expiresAt` at transition check time**. Once expired, never resurrect an old hold when a late payment callback arrives.

### 9.1. Server clock is the authority

Never trust browser/mobile timestamps to decide hold validity. Avoid independent JVM clock drift decisions. Use database time authority inside local transactions, NTP synchronization, and UTC timestamps for audits.

Monotonic clocks work for measuring durations inside a single process; monotonic values from two processes cannot be compared across machines. Persisted `expiresAt` needs explicit format, timezone, and precision.

### 9.2. Cleanup lag

If an expiry worker runs every 30 seconds, `R` can sit 20 seconds past `expiresAt` before being marked `EXPIRED`. Confirm eligibility **already ended per contract**, even though `heldCount` has not decremented yet. This is temporary capacity retention, never grounds for late confirmation.

To reclaim capacity faster, scan more frequently, clean up opportunistically during `Reserve`, or use deadline jobs—always preserving invariants and atomic transitions.

### 9.3. Do not equate Redis TTL with business expiration

A Redis key disappearing does not atomically decrement `heldCount` in PostgreSQL. Eviction or failover also differs from business expiration. Using Redis as the owner requires atomic scripts/transactions, persistence, well-understood replication/failure semantics, auditing, and reconciliation. When preventing overselling and retaining terminal evidence, storing reservations in the owning database is usually easier to reason about.

## 10. Confirm–Expire race

Example:

~~~text
Reservation R ACTIVE, expiresAt=10:00:00

09:59:59.900  Confirm worker receives command
10:00:00.010  Expiry worker finds R overdue
10:00:00.030  Both workers contend to update R
~~~

Neither worker may decide from a private snapshot and overwrite. If Confirm wins before deadline per rule, `R` → `CONFIRMED`. If Expire wins or deadline is invalid, `R` → `EXPIRED`. **Only one terminal transition commits**, and counters match that terminal state.

### 10.1. Transaction pseudocode

~~~text
BEGIN
SELECT reservation FOR UPDATE

if state == CONFIRMED and same operation:
    return already confirmed

if state != ACTIVE:
    return state-specific conflict

dbNow = authoritative clock

if dbNow >= expiresAt:
    state = EXPIRED
    heldCount -= quantity
    write outbox ReservationExpired
    COMMIT
    return expired outcome

state = CONFIRMED
heldCount -= quantity
allocatedCount += quantity
write outbox ReservationConfirmed
COMMIT
return confirmed outcome
~~~

In real implementations, each branch must commit cleanly and map results accurately. Never throw an unchecked exception after updating `EXPIRED` if Spring's default `@Transactional` rollback rule will undo the cleanup.

### 10.2. Release–Expire race

When a user cancels just as the expiry sweeper runs, both try to decrement `heldCount`. Only one transition (`ACTIVE` → `RELEASED`/`EXPIRED`) succeeds. The second sees a terminal state and does not decrement twice.

### 10.3. Confirm–Confirm race

Two retries of the same operation across two replicas must produce one allocation effect. One transaction transitions state; the other receives the stored outcome per idempotency policy. A confirm from a different order must be rejected.

### 10.4. Extend–Expire race

If a renewal arrives after the deadline, reject it. When both compete, check state/time/version at the owner. Never rely on client-side countdown timers.

## 11. Bounded reservation extensions

For example, when a user goes through 3-D Secure, identity verification, or special checkout steps.

An `Extend`/`Renew` API should enforce:

- Authorized owner/principal.
- State still `ACTIVE` and unexpired.
- Maximum renewal count and maximum total lifetime.
- New `expiresAt` calculation never exceeding `maxDeadline`.
- Version/idempotency to handle concurrent renewals.
- Audit reason (3DS, manual approval, support intervention).
- Returning the new `expiresAt` to the client.

Overly long TTLs lock capacity for abandoned carts; overly short TTLs cause payments to succeed while confirmations fail. Base policies on actual checkout duration, abandonment rates, and resource scarcity.

### 11.1. Never allow unbounded client extensions

Never let clients submit arbitrarily distant `expiresAt` values or allow `GET` requests to silently extend holds. Automatic extensions must be capped and tied to proof the user is still active in the flow.

### 11.2. Extending a group

A checkout may hold Inventory, a Delivery Slot, and a Promotion quota with different TTLs. Extending Inventory does not automatically extend the voucher. The coordinator must track **the earliest deadline among mandatory holds** or apply a clear orchestration policy.

## 12. Idempotency for Reserve, Confirm, and Release

In distributed systems, requests resend because:

- Clients lose connectivity.
- Gateways/SDKs perform controlled retries.
- Brokers deliver messages at least once.
- Workers restart before acknowledging.
- Callers time out even after state committed.

Idempotency keys / operation IDs allow providers to recognize **the same logical action**.

### 12.1. Reserve API

~~~http
POST /v1/reservations
Idempotency-Key: ord-101-reserve-v1
Content-Type: application/json

{
  "operationId": "ord-101",
  "resourceId": "sku-88",
  "quantity": 2
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/reservations/res-772
Content-Type: application/json

{
  "reservationId": "res-772",
  "state": "ACTIVE",
  "quantity": 2,
  "expiresAt": "2026-11-11T09:10:00Z"
}
~~~

If two requests with the same key arrive concurrently, unique constraints/transactions must prevent creating two holds. When the key already exists:

- Same logical payload: return the valid stored record/result per contract.
- Different payload: 409 Conflict.
- Key past retention window: late-retry rules must prevent silently creating a duplicate hold.

### 12.2. Confirm API

~~~http
POST /v1/reservations/res-772/confirm
Idempotency-Key: ord-101-confirm-v1
Content-Type: application/json

{
  "orderId": "ord-101"
}
~~~

If confirm already succeeded for the same operation, duplicate requests return the terminal outcome without incrementing `allocatedCount`. If the reservation is `EXPIRED`, return conflict/expired; never treat a retry as a reason to revive `R`.

### 12.3. Release API

~~~http
POST /v1/reservations/res-772/release
Idempotency-Key: ord-101-release-v1
~~~

Duplicate releases must not decrement `heldCount` twice. If already `CONFIRMED`, the endpoint may reject and direct callers to a separate allocation-cancellation workflow. If `EXPIRED`, it may return "already no longer held" per contract while preserving terminal state and audit history.

### 12.4. Idempotency scope

Define tenant + operation type + key, payload fingerprint, `IN_PROGRESS`/`COMPLETED` status, transactional uniqueness, and retention. Never rely on headers alone; enforce at the owner.

## 13. Saga/TCC flow: Reserve → Payment → Confirm

~~~text
Order Coordinator        Inventory Owner          Payment Owner
        |                       |                        |
        |---- Reserve --------->|                        |
        |<--- R ACTIVE ---------|                        |
        |                                                |
        |---------------- Authorize --------------------->|
        |<-------------- AUTHORIZED/UNKNOWN --------------|
        |                       |                        |
        |---- Confirm --------->|                        |
        |<--- CONFIRMED --------|                        |
        |                                                |
        |---- Update Order COMPLETED locally             |
        +---- Publish domain events                      |
~~~

This sequence is illustrative, not universal across every payment provider. Real flows may authorize first, reserve first, capture later, or combine steps. Every ordering brings distinct failure windows and compensations.

### 13.1. TCC and Saga differ from database 2PC

Try/Reserve acquires a temporary hold; Confirm finalizes; Cancel releases. This mirrors **Try–Confirm–Cancel (TCC)**. It is a business protocol built on local transactions, not ACID two-phase commit across all databases.

A Saga can include services without native TCC support: Payment authorize/void/capture/refund, Inventory reserve/confirm/release, and Order state transitions. The coordinator models each capability explicitly.

### 13.2. Payment `FAILED` case

~~~text
Inventory R ACTIVE
Payment Authorize FAILED
Coordinator:
  Order -> PAYMENT_FAILED
  Release R with same logical release operation
  On Release timeout: query state/retry idempotently
~~~

Never mark a reservation released merely because the command was sent. If release fails, expiry workers and reconciliation must clean up.

### 13.3. Payment succeeds, but Confirm fails

Payment may be `AUTHORIZED` or `CAPTURED`, yet Inventory `R` already `EXPIRED` and capacity was allocated to `R2`.

**Never confirm stale `R` by ignoring expiration.** Business-dependent options:

- Void authorization if not yet captured.
- Refund if captured and policy requires.
- Create a new reservation if capacity remains, only after an explicit business decision/approval.
- Move Order to `COMPENSATION_PENDING`/`RECONCILIATION` if outcome is unclear.
- Communicate accurate status to the user; never promise stock/seats without confirmation.

### 13.4. No magic ordering avoids all failures

Capturing before Confirm risks "charged customer, but out of stock." Confirming before Capture risks "allocated stock, but failed to collect payment." Sagas need compensations, state machines, and recovery for both paths.

## 14. Timeouts do not prove failure

~~~text
Order ---- Confirm(R) ----> Inventory
                            |
                            +-- COMMIT state=CONFIRMED
                            |
                            X response lost
Order sees timeout
~~~

Order does not know whether Confirm failed. Issuing a new `Reserve` or unilaterally marking `EXPIRED` can be wrong. Do this instead:

1. Persist the operation ID before sending.
2. Query reservation status after timeout.
3. Retry with **the same** confirm operation key if status is undetermined and still valid.
4. Check terminal outcome against Inventory's source of truth.
5. Reconcile Payment/Order to complete the workflow.

### 14.1. Payment timeouts are similar, but riskier

A payment gateway may have charged/authorized funds before the response was lost. Never create a new payment with a fresh key just to "retry." Query operation status, webhooks, provider statements, or reconciliation workflows.

### 14.2. Order states you may need

~~~text
WAITING_RESERVATION
WAITING_PAYMENT
PAYMENT_OUTCOME_UNKNOWN
WAITING_CONFIRMATION
CONFIRM_OUTCOME_UNKNOWN
COMPLETED
EXPIRED_NEEDS_RECONCILIATION
COMPENSATION_PENDING
CANCELLED_FINAL
FAILED_FINAL
~~~

State names are illustrative. What matters is having a place to record **`UNKNOWN`** and a next action for recovery workers, instead of forcing every timeout to `FAILED`.

## 15. Eventual consistency and transactional outbox

Scenario:

~~~text
Inventory transaction:
  R ACTIVE → CONFIRMED
  COMMIT

Process crashes before sending ReservationConfirmed event.
~~~

If Order relies solely on broker events, it can stall even though Inventory confirmed. Use **transactional outbox**:

~~~text
Local Inventory DB transaction
  +-- update reservation state
  +-- update capacity counters
  +-- insert outbox event
              |
             COMMIT
              |
Outbox relay → Message Broker → Order consumer
                                     |
                                dedup/check version
~~~

State mutation and publish intent share one local transaction. The relay may emit duplicates if it crashes after publishing and before marking sent, so consumers must remain idempotent.

### 15.1. Event envelope

~~~json
{
  "eventId": "evt-555",
  "eventType": "ReservationConfirmed",
  "reservationId": "res-772",
  "orderId": "ord-101",
  "resourceId": "sku-88",
  "quantity": 2,
  "aggregateVersion": 3,
  "occurredAt": "2026-11-11T09:04:20Z"
}
~~~

Events are not the sole source of truth; the owner DB holds the terminal record. When receiving out-of-order events, consumers use `aggregateVersion` and their own state, or query the owner for clarity.

### 15.2. Out-of-order messages

`ReservationCreated` v1, `ReservationExtended` v2, and `ReservationConfirmed` v3 can arrive out of order due to broker behavior, retries, or replays. Never let a late `Created` v1 overwrite `Confirmed` v3. Never rely blindly on "last message wins."

### 15.3. Effect-level exactly once

Brokers often provide only at-least-once delivery within a scope; the business effect "allocated once" must be protected by state transitions, unique constraints, and idempotency. Never infer system-wide exactly-once purely from using an outbox.

## 16. Expiry workers and cleanup

A worker scans `ACTIVE` reservations where `expiresAt <= now`:

~~~text
Every interval:
  scan bounded batch ACTIVE + overdue
  claim/lock records
  transition ACTIVE → EXPIRED atomically
  decrease heldCount
  insert outbox ReservationExpired
  commit
~~~

### 16.1. Two workers must never release twice

If A and B both select `R`, only one worker may perform the transition. Use row locks, `SELECT FOR UPDATE SKIP LOCKED` (if supported by the DB), conditional `UPDATE`s, or appropriate queue leases/fencing. Local `synchronized` blocks do not protect across replicas.

### 16.2. Batched cleanup

Index on `(state, expiresAt)`, bound batch sizes, keep transactions short, and avoid long table locks. Monitor backlog and lag. For heavy hotspots, apply appropriate partitioning/sharding/worker coordination.

### 16.3. Opportunistic expiration

When a new `Reserve` discovers capacity held by overdue reservations, the owner can expire those records before its admission check within the same transactional rules. This improves availability, provided full scans/excessive locks are avoided and invariants remain intact.

### 16.4. Retention

Never delete records immediately upon expiry if needed for payment reconciliation or late retries. Retain terminal records per policy, then archive or purge safely.

## 17. Fencing tokens and stale delayed tasks

For resources like GPU leases or exclusive job processing:

~~~text
Worker A holds lease epoch=41.
A pauses for a long time.
Lease expires.
Worker B receives lease epoch=42 and starts processing.
A wakes up and sends a write with epoch=41.
~~~

If storage/resource only checks whether A *once* held a lease, the stale command overwrites B. **Monotonically increasing fencing tokens** per grant, validated by the receiver, block this:

~~~text
receiver has accepted epoch=42
write(epoch=41) → rejected
~~~

An expired TTL key does not automatically stop a stale worker from executing downstream side effects. Fencing must be enforced at the write target. For seat holds, the equivalent is `reservationId`/version/terminal state; stale confirms cannot beat newer reservations.

## 18. Multiple resources in one checkout

An order may require:

~~~text
Order O
  ├─ Inventory reservation R1 (TTL 10m)
  ├─ Delivery slot reservation R2 (TTL 6m)
  └─ Promotion reservation R3 (TTL 8m)
~~~

The coordinator must track each hold's deadline and global preconditions. If all three must confirm, the effective earliest deadline is 6 minutes unless an explicit renewal policy applies.

### 18.1. Partial reserve failure

Inventory succeeds, Delivery slot fails. The coordinator must release `R1` (and `R3` if held). If release times out, query status/retry idempotently. Never report "checkout failed and all resources returned" without evidence.

### 18.2. Business-hold deadlocks

~~~text
Order A holds X, waits for Y
Order B holds Y, waits for X
~~~

Enforce a fixed resource acquisition ordering, bounded TTLs, fail-fast semantics, or atomic multi-resource holds when owned by one service. Never hold DB locks across a Saga.

### 18.3. Reservation groups

If one Inventory owner holds multiple SKUs, it can create a group reservation and line items inside one DB transaction if supported. If line items span independent warehouses/owners, use workflows and compensation; never call it an atomic global reserve without basis.

## 19. Security and preventing hold abuse

Reservations can be abused to exhaust inventory without buying:

- Scripts creating thousands of holds to block legitimate buyers.
- Callers forging `ownerId`/`tenantId` to hold or confirm others' resources.
- Clients inflating TTLs to hours.
- Bots endlessly extending holds to lock resources indefinitely.
- Guessing `reservationId` values to read other users' states.
- Retries without payload checks creating new holds once old idempotency keys expire.

Defenses depend on the product:

- AuthN/AuthZ and resource ownership checks.
- Per-tenant/principal rate limits and quotas; bot protection where needed.
- Caps on active holds per account, max quantity, max TTL, and renewal count.
- Idempotency scoping and unique constraints.
- Input validation, TLS, and service identity/mTLS as appropriate.
- Never trust client-supplied time, price, or owner.
- Exclude tokens, cookies, and unnecessary PII from logs/traces.
- Monitor abuse signals without causing false positives that block valid customers.

## 20. Illustrative API contracts

| Method / Route | Meaning |
| --- | --- |
| `POST /v1/reservations` | Create reservation with idempotency key |
| `GET /v1/reservations/{id}` | Read state/`expiresAt` subject to authorization |
| `POST /v1/reservations/{id}/confirm` | Confirm an unexpired hold |
| `POST /v1/reservations/{id}/release` | Return unconfirmed resources |
| `POST /v1/reservations/{id}/extend` | Bounded extension |
| `GET /v1/operations/{id}` | Query undetermined operation outcome |

### 20.1. Commonly considered HTTP status codes

| Scenario | Possible Response | Note |
| --- | --- | --- |
| Reserve created | 201 Created | Returns `reservationId`, `expiresAt` |
| Confirm succeeded | 200 OK | Returns terminal `CONFIRMED` |
| Confirm processing async | 202 Accepted | No final outcome yet; must poll |
| Insufficient capacity | 409 Conflict | No hold created |
| Reservation expired | 409 or 410 per contract | Must not re-confirm stale `R` |
| Key reused with different payload | 409 Conflict | Protects idempotency |
| Unauthorized | 403/404 per security policy | Avoid leaking resource existence |
| Too many reservations | 429 Too Many Requests | Quota/rate limit |
| Dependency unavailable | 503 or domain code | Never infer definitive outcome |
| Gateway timeout | 504 at gateway | Mutation may have already committed |

No single HTTP mapping fits every product; document exact semantics, business error codes, and retry policies.

### 20.2. 202 is not final success

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-909
Content-Type: application/json

{"operationId":"op-909","state":"PROCESSING"}
~~~

Clients must never issue tickets or display "purchase succeeded" solely on 202. Wait for the terminal outcome per contract.

## 21. Java/Spring Boot: local transaction examples

Below is architecture-focused pseudo-Java; repository/exception names are simplified—add imports, validation, security, and error handling when implementing.

~~~java
public record ReserveRequest(
    String resourceId,
    long quantity,
    String orderId
) {}

public record ReservationView(
    String id,
    String state,
    Instant expiresAt
) {}
~~~

### 21.1. Reserve inside a transaction

~~~java
@Transactional
public ReservationView reserve(
        String tenantId,
        String key,
        ReserveRequest input) {

    // Check whether idempotency key was already used.
    // Same key + same payload -> return prior logical result.
    // Same key + different payload -> conflict.
    // Validate authorization and quantity > 0.

    int changed = jdbc.update(
        """
        UPDATE resource_capacity
           SET held_count = held_count + ?
         WHERE resource_id = ?
           AND total_capacity - held_count - allocated_count >= ?
        """,
        input.quantity(),
        input.resourceId(),
        input.quantity());

    if (changed != 1) {
        throw new InsufficientCapacityException();
    }

    Instant expiresAt = databaseTime.now()
        .plus(ttlPolicy.forResource(input.resourceId()));

    // INSERT ACTIVE reservation and outbox event
    // in the same transaction as UPDATE capacity.
    return reservationRepository.createAndReturn(
        tenantId, key, input, expiresAt);
}
~~~

If two callers collide on the same key concurrently, a unique constraint may cause one transaction to roll back. Do not attempt to continue using a failed transaction; query the committed key outcome through the retry/idempotency path.

### 21.2. Confirm inside a row-locked transaction

~~~java
@Transactional
public ConfirmOutcome transitionConfirm(
        String reservationId,
        String operationId) {

    Reservation r = reservationRepository.lockById(reservationId);

    if (r.state() == CONFIRMED && r.matches(operationId)) {
        return ConfirmOutcome.confirmed(r);
    }

    if (r.state() != ACTIVE) {
        return ConfirmOutcome.conflict(r.state());
    }

    Instant now = databaseTime.now();

    if (!now.isBefore(r.expiresAt())) {
        reservationRepository.markExpired(r);
        capacityRepository.releaseHeld(r.resourceId(), r.quantity());
        outboxRepository.appendExpired(r);
        return ConfirmOutcome.expired(r);
    }

    reservationRepository.markConfirmed(r, operationId);
    capacityRepository.moveHeldToAllocated(
        r.resourceId(), r.quantity());
    outboxRepository.appendConfirmed(r);
    return ConfirmOutcome.confirmed(r);
}
~~~

This method returns an outcome so the transaction **commits** before the controller maps `EXPIRED` to HTTP 409. Throwing an unchecked exception immediately after marking `EXPIRED` under default Spring `@Transactional` rules would roll back the transaction and discard the cleanup.

### 21.3. Controller mapping state to HTTP

~~~java
@PostMapping("/v1/reservations/{id}/confirm")
public ResponseEntity<?> confirm(
        @PathVariable String id,
        @RequestHeader("Idempotency-Key") String operationKey) {

    ConfirmOutcome outcome =
        reservationService.transitionConfirm(id, operationKey);

    return switch (outcome.state()) {
        case CONFIRMED -> ResponseEntity.ok(outcome.view());
        case EXPIRED -> ResponseEntity.status(409)
            .body(Map.of("code", "RESERVATION_EXPIRED"));
        default -> ResponseEntity.status(409)
            .body(Map.of("code", "INVALID_RESERVATION_STATE"));
    };
}
~~~

This illustrates structure. Production code must verify caller, tenant, payload, expiry semantics, versions, and deadlock/retry policies. Avoid calling external services over the network inside a local DB transaction for seconds whenever avoidable.

### 21.4. Optimistic locking and JPA

`@Version` on reservations helps detect concurrent overwrites, yet `@Version` **alone does not guarantee the capacity invariant** if requests still read available stock and insert unconditionally. Capacity rows/constraints must be protected independently.

### 21.5. Never treat replica RAM as source of truth

A `ConcurrentHashMap` in Inventory replica A does not sync with B; static locks do not protect across pods. Reservations must survive restarts and be queryable by other workers/reconcilers.

## 22. Coordinator and recovery mechanisms

Order must persist workflow state:

~~~text
SagaRecord:
  sagaId
  orderId
  reservationIds[]
  paymentOperationId
  currentStep
  lastKnownPaymentState
  lastKnownInventoryState
  retryCount
  nextAction
  updatedAt
~~~

An Order transaction updates state and outbox commands/events. Workers read state, invoke the next service, and persist outcomes. If a worker dies, another worker can resume the workflow.

### 22.1. Controlled retries

- Preserve the same operation ID across retries.
- Use backoff and jitter for transient errors.
- Bound retries by deadline/capacity.
- Never infinitely retry confirming an expired hold.
- Never issue a new payment request with a fresh key while the old outcome is undetermined.
- Use DLQ/manual remediation when automatic recovery is impossible.
- Never equate "sent Release" with "released successfully."

### 22.2. Reconciliation

Detect anomalies:

- `ACTIVE` past `expiresAt` and not yet cleaned up.
- `CONFIRMED` in Inventory while Order remains `WAITING`.
- `CAPTURED` Payment while Inventory is `EXPIRED`.
- Order `COMPLETED` while reservation is unconfirmed.
- Outbox events unpublished past threshold.
- Counters mismatching the sum of `ACTIVE`/`CONFIRMED` records.

Not every mismatch can be auto-repaired; some require refunds, ticket cancellations, or customer contact.

## 23. Late payment callbacks

~~~text
T0 Inventory Reserves R, expiresAt=T+10m
T1 Payment auth/capture takes a long time
T2 R EXPIRES and capacity is returned
T3 Another customer reserves the freed capacity
T4 Payment SUCCESS callback arrives for the old order
~~~

Never transition `R` from `EXPIRED` to `CONFIRMED`. If funds were authorized, void per provider; if captured, refund; if Payment remains `UNKNOWN`, query the outcome. A new reservation may only be created after a fresh admission check, never reusing expired rights.

### 23.1. Webhooks guarantee neither uniqueness nor ordering

Callbacks can be duplicated, delayed, or out of order. Consumers must use `eventId`/`operationId` and a state machine. Never let a `FAILED` callback arriving after `SUCCESS` regress an Order if provider state forbids it.

### 23.2. Compensation is not a global transaction rollback

Refunds take time, incur fees, and can fail. Sent emails cannot be recalled. A compensating action is a new business operation with idempotency, audits, and statuses. Never promise customers all side effects were "rolled back" without evidence.

## 24. Monitoring and SLOs

| Metric | What to Understand |
| --- | --- |
| Active holds | How many `ACTIVE` reservations exist |
| Held/allocated/available capacity | Utilization and invariant health |
| Reserve accept/reject rate | Scarcity and contention levels |
| Time-to-confirm P50/P95/P99 | Basis for choosing TTL |
| Expiry/abandon rate | Cart abandonment; TTL too short or too long |
| Expiry cleanup lag | How long resources stay held past deadline |
| Confirm after expiry | Checkout/callbacks running too slowly |
| Terminal state conflicts | Confirm/release/expire races |
| Idempotency dedup hits | Retries and duplicate operations |
| Reconciliation backlog age | Workflows lingering in `UNKNOWN` too long |
| Payment captured but expired | Financial exposure needing priority |
| Compensation pending | Incomplete voids/refunds/releases |
| Outbox lag / DLQ | Event propagation/recovery health |
| Invariant violations | Urgent oversell alerts |

HTTP 200 does not prove checkout correctness; timeouts do not prove failure. Measure **logical operation outcomes**, terminal states, and business inconsistencies.

### 24.1. Traces and logs

~~~text
trace/order:
  Order.createSaga
  Inventory.reserve
  Payment.authorize
  Inventory.confirm
  Order.commitFinalState
  Outbox.publish
~~~

Long-running sagas can use trace links/correlation rather than keeping one span open for minutes. Keep raw access tokens, cookies, card numbers, and unnecessary PII out of logs. Metrics should not use individual `reservationId` values as unbounded-cardinality labels.

## 25. Mandatory tests

### 25.1. Reserve–Reserve contending for last unit

~~~text
Given: capacity=1, held=0, allocated=0
When: A and B concurrently Reserve(quantity=1)
Then:
  only one ACTIVE reservation is created
  held+allocated <= capacity
  the losing request receives insufficient capacity
~~~

### 25.2. Confirm–Confirm duplicate requests

~~~text
Given: R ACTIVE, quantity=1
When: two replicas concurrently Confirm(R, same operation)
Then:
  R transitions to CONFIRMED once
  held decrements by 1, allocated increments by 1
  duplicate request receives terminal outcome without extra side effects
~~~

### 25.3. Confirm–Expire near deadline

~~~text
Given: R ACTIVE, expiresAt=T
When: confirm and expiry transactions contend on the row at T
Then:
  only one terminal transition wins
  counters match the state accurately
  confirm past deadline never revives R
~~~

Use controllable clocks and integration DB tests under real isolation levels. Avoid raw `sleep()` calls in wall-clock time that make tests flaky.

### 25.4. Extend–Expire

Extensions before deadline succeed per policy; past deadline they fail. Concurrent renewals never exceed max lifetime. Client-supplied `expiresAt` values are ignored/rejected.

### 25.5. Release–Expire

Two workers try to release `R` concurrently. `held` decrements only once; duplicate events are deduplicated by consumers.

### 25.6. Crash after commit before response

~~~text
Given: Confirm(R) committed
When: Inventory replica crashes before returning 200
Then:
  Retry/query with the same operationId sees CONFIRMED
  No second allocation is created
~~~

### 25.7. Crash after DB commit before event publish

Outbox relay publishes the event after restart. On duplicate publication, the Order consumer transitions state only once.

### 25.8. Payment succeeds when `R` expired

When a Payment callback succeeds after Inventory `R` expired and capacity went to another customer, `R` stays `EXPIRED`; Order enters reconciliation/compensation per policy.

### 25.9. Other faults

- Clock skew across replicas.
- Network partition between Order ↔ Inventory.
- Retry storms, broker duplicates, out-of-order events.
- Database deadlocks/timeouts/rollbacks.
- Expiry worker crashing mid-batch.
- Client clicking Confirm and Cancel concurrently.
- Resource groups reserving some line items while others fail.
- Idempotency key reused with a different payload.
- Delayed Release and Payment callbacks across rolling deploys.

Critical assertions:

~~~text
held >= 0
allocated >= 0
held + allocated <= totalCapacity

each reservation has at most one terminal state
each logical Confirm has at most one allocation effect
every ACTIVE record has a valid expiresAt
every UNKNOWN workflow has a reconciliation path
~~~

## 26. Anti-patterns

**"Just `SELECT available` and then `INSERT`."**  
Fails under concurrent requests. Atomic admission/transactions are required.

**"Java `synchronized` is enough to prevent overselling."**  
Fails across replicas; a local mutex is not a distributed invariant.

**"Keep a DB transaction open waiting for customer payment."**  
Causes lock contention and connection exhaustion. Use persistent business reservations.

**"Redis TTL deleting the key makes everything safe."**  
Not when capacity lives in another store or audits/reconciliation are required.

**"If the expiry worker runs late, the hold can still confirm."**  
No, if the contract enforces `expiresAt`. Cleanup lag differs from expiration semantics.

**"For duplicate Confirm, just return 200."**  
Verify matching owner/operation and never transition state twice.

**"Payment timeout = not charged."**  
False. Query the provider and reconcile.

**"A success callback can revive an expired reservation."**  
That can break invariants because the resource may already belong to someone else.

**"Outbox guarantees system-wide exactly once."**  
No. The relay can emit duplicates, so consumers must be idempotent.

**"Compensation is ACID rollback."**  
False. Refunds, voids, and cancellations are separate business operations that can fail.

**"Delete all expired records immediately."**  
You lose evidence needed for late retries and payment reconciliation.

**"Every resource type should share the same TTL."**  
No. Tickets, stock, bookings, coupons, and payment authorizations have different lifespans and risks.

## 27. Practice exercises

### Exercise 1 — Last seat
A seat has `capacity=1`. Two customers on two replicas concurrently call `Reserve`. Write the transaction/conditional `UPDATE` and idempotency logic so exactly one wins.

### Exercise 2 — Confirm right at expiration
`R` is `ACTIVE`, `expiresAt=10:00`. Confirm starts at 09:59:59.900; sweeper enters at 10:00:00.010. Define the clock/time rules, transaction, terminal state, and test.

### Exercise 3 — Payment succeeded, but inventory was lost
Payment success callback arrives after 7 minutes; hold TTL=5 minutes, and stock was allocated to another customer. Design Order states, void/refund or fresh reservation, reconciliation, and customer messaging.

### Exercise 4 — Two expiry workers
A and B both pick up an expired `ACTIVE` reservation `R` with `quantity=3`. Ensure only one decrements `heldCount`, emits the outbox event in the same transaction, and consumers remain idempotent.

### Exercise 5 — Group of three resources
Checkout requires Inventory TTL 10m, Delivery TTL 6m, and Promotion TTL 8m. Build a deadline plan, renewal/release policy, partial-reservation compensation, and deadlock prevention.

### Exercise 6 — Timeout after commit
Inventory confirmed, yet the response was lost. The client retries against a different replica. Design the `GET` operation status endpoint, idempotency key, and terminal response.

### Exercise 7 — Clock drift
Node A is 5 seconds fast; Node B is 7 seconds slow. Prove why database time authority and atomic state transitions prevent inconsistent outcomes.

### Exercise 8 — Redis vs. database
A team wants to store hold TTL keys in Redis while updating capacity in PostgreSQL. Identify failure windows and propose a storage/reconciliation design that preserves the invariant.

### Exercise 9 — Reconciliation dashboard
There are 15 `ACTIVE` reservations 2 minutes overdue, 3 `CAPTURED` Payments with `EXPIRED` Inventory, and 5 unpublished outbox events. Prioritize handling, metrics/alerts, and runbooks.

## 28. Design checklist

### Domain and contract
- [ ] Resource owner and invariants are designated.
- [ ] Reservation state machine and terminal states are specified.
- [ ] `CONFIRMED` has exact meaning, distinct from payment settlement.
- [ ] Reserve, Confirm, Release, Expire, and Extend have preconditions and side effects.
- [ ] APIs specify idempotency key scope, payload identity, and retention.
- [ ] Time authority, UTC, `expiresAt`, and `<` vs. `<=` boundary rules are explicit.
- [ ] TTL/renewals/max lifetime are grounded in business metrics.

### Correctness and concurrency
- [ ] Capacity invariants are enforced by database transactions/constraints.
- [ ] Reserve–Reserve cannot oversell.
- [ ] Confirm–Expire lets only one terminal state win.
- [ ] Release–Expire cannot decrement `held` twice.
- [ ] Counters, reservation state, and outbox share one local transaction.
- [ ] Lock ordering and deadlock/retry policies are defined.
- [ ] Transactions are never held open across user checkout.

### Distributed workflow
- [ ] Saga/Order/Payment/Inventory each keep distinct state and correlations.
- [ ] Timeouts are treated as `UNKNOWN` lacking final evidence.
- [ ] Late, duplicate, and out-of-order payment callbacks are handled.
- [ ] Void/refund/cancel compensations are idempotent.
- [ ] Outbox and consumer deduplication/replay are designed.
- [ ] Expiry workers support safe claiming, batching, and recovery.
- [ ] Reconciliation has owners, SLAs, and manual remediation.

### Operations
- [ ] AuthN/AuthZ, tenant isolation, anti-abuse, and hold limits are enforced.
- [ ] Metrics cover held/allocated counts, expiry lag, conflicts, and compensation backlogs.
- [ ] Logs/traces carry operation correlation without tokens or PII.
- [ ] Concurrency, fault injection, restarts, and rolling deployments are tested.
- [ ] Terminal record retention/audits are configured properly.
- [ ] Runbook exists for `Payment CAPTURED` with `Inventory EXPIRED`.

## 29. ADR template

~~~markdown
# ADR: Reservation with Expiry and Final Confirmation

## Context
- Resource and owner:
- Capacity invariant:
- Expected throughput / contended resources:
- Checkout P95/P99 and TTL:
- Participating services:

## Decision
- State machine:
- Time authority and expiry semantics:
- Storage + transaction boundary:
- Admission / conditional updates:
- Confirm–Expire race:
- Extend policy:
- Idempotency keys / operation IDs:
- Outbox / inbox / event ordering:
- Payment outcomes / compensation:
- Reconciliation:
- Security / abuse controls:

## Alternatives
- No reservation, validate at commit:
- Redis TTL only:
- Long database transaction:
- TCC/Saga:
- Escrow / other capacity models:

## Risks
- Contention / overselling:
- Held capacity lost sales:
- Cleanup lag:
- Payment mismatches:
- DB/broker outages:
- Rollbacks / upgrades:

## Evidence
- Concurrency tests:
- Fault injection:
- Saga recovery tests:
- Metrics/alerts:
- Reconciliation runbook:
~~~

## 30. Summary

**A reservation is a temporary right to a finite resource, with an owner, state, identifier, and expiration.** It lets multi-service workflows proceed without holding multi-minute database locks, yet it is only reliable when state transitions and invariants are enforced at the resource owner.

Core principles:

1. **Holding and confirming must be atomic at the owner.** No overselling, no dual terminal transitions.
2. **Expiration is a business rule.** Deadlines rely on server clocks, never client countdowns or worker schedules.
3. **Confirm/release/expire must be idempotent.** Retries must never double allocations or decrement held twice.
4. **Timeouts do not prove failure.** Query status and reconcile when operation outcomes are uncertain.
5. **Payment and Inventory do not share a local transaction.** Saga/TCC and compensation must cover failure windows.
6. **Never revive expired reservations.** If payment succeeded after capacity was lost, use void/refund or a new flow with fresh admission checks.
7. **Events need outboxes and consumer deduplication.** Never assume brokers deliver once or in order in every scenario.
8. **Recovery and observability are part of the design.** Expiry workers, Saga state, reconciliation, and audits must survive restarts.

Final review question: **"When Confirm arrives at the exact moment of Expire, payment commits yet the response is lost, or a callback arrives after another customer took the resource, does your system still protect capacity, customer funds, and a single final outcome?"** The answer must come from state machines, transactions, idempotency, reconciliation, and repeatable fault tests.
