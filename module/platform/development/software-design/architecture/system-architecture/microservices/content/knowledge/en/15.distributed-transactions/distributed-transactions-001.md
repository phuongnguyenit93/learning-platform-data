# Why Local ACID Transactions Do Not Span Multiple Services

## Lesson Objectives

In a monolithic application using a single database, developers are accustomed to placing multiple SQL statements inside a single transaction: if all succeed, COMMIT; if one statement fails, ROLLBACK. The database's ACID properties make changes within that transaction scope behave consistently and predictably.

When splitting a system into Microservices, a business flow often spans multiple services, multiple databases, and external systems such as payment gateways, shipping carriers, or email providers. Each service can execute an ACID transaction on its own database, but **a COMMIT in the Order Service does not automatically cause the Payment Service or Inventory Service to COMMIT; likewise, a ROLLBACK in the Order Service does not undo side effects that another service has already executed**.

This is the central problem of **distributed transactions**: ensuring business invariants while multiple independent systems can fail, be slow, miss notifications, or respond out of order.

After this lesson, you will be able to:
- Explain accurately what ACID guarantees and within what scope.
- Distinguish between local transaction, distributed transaction, distributed workflow, and eventual consistency.
- Analyze the failure windows between a database COMMIT and an API call or event publication.
- Understand why placing `@Transactional` in Spring Boot does not create a transaction across Microservices.
- Compare Saga, transactional outbox, idempotency, reconciliation, and two-phase commit (2PC).
- Design a state machine for order placement, inventory reservation, and payment flows.
- Test the failure scenarios that happy-path integration tests often miss.

## 1. What is ACID?

ACID refers to four familiar properties of a database transaction:

| Property | Meaning | Example |
| --- | --- | --- |
| Atomicity | Within a transaction, changes are committed or rolled back as a single transactional unit | Debiting one account and crediting another in the same DB |
| Consistency | A transaction moves the database from one valid state to another according to designed constraints | UNIQUE, FOREIGN KEY, CHECK, business logic inside the transaction |
| Isolation | Concurrent transactions are isolated according to the isolation level and mechanisms supported by the database | Preventing disallowed forms of contention |
| Durability | Committed data is stored durably according to the database's guarantees | A restart does not lose a confirmed transaction |

ACID does not mean the database automatically understands every business rule. If the application does not declare and enforce an invariant, the database cannot infer it. Isolation also has different levels—such as READ COMMITTED, REPEATABLE READ, or SERIALIZABLE—with different possible anomalies.

More importantly, **ACID has a scope**: typically a single transaction managed by a specific database or transaction manager. A COMMIT statement in the Order DB does not magically broadcast a signal to the Inventory DB, Kafka, or a PSP so that they all commit together.

### 1.1. Local transactions work well with a single data source

Example of transferring money within a single database:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 'A';

UPDATE accounts
SET balance = balance + 100
WHERE id = 'B';

INSERT INTO ledger_entries(id, description)
VALUES ('tx-100', 'Transfer 100 from A to B');

COMMIT;
~~~

This SQL is illustrative only; a production system also needs balance checks, locks/conditional updates, currency handling, ledger invariants, and concurrency control. However, all three operations in the same database can sit under one transaction manager and a single COMMIT.

If an error occurs before commit, the transaction can roll back all local changes. Once the commit is acknowledged, durability preserves the result according to the database's guarantees.

### 1.2. Local consistency does not imply global consistency

An Orders database can remain completely consistent with its constraints: every Order has a valid status and a non-negative total amount. A Payments database can likewise be consistent: every Payment has a unique identifier and a status within the allowed set.

Yet across the whole system, we can still end up with:

~~~text
Orders DB:    order-471 = CONFIRMED
Payments DB:  payment-471 = REJECTED
Inventory DB: reservation-471 = NOT_FOUND
~~~

None of the three databases violates any local constraint, yet the business invariant "a CONFIRMED order must have payment and reserved inventory" has been violated.

The distributed problem arises from **the relationship between independent sources of truth**, not necessarily because any individual database lacks ACID.

## 2. Example: Checkout across three services

Suppose a checkout flow needs to:

1. Have Order Service create a pending order.
2. Have Inventory Service reserve stock.
3. Have Payment Service authorize payment via a PSP.
4. Have Order Service confirm the order.

~~~text
Client
  |
  v
Order Service ----> Orders DB
  |
  +-------------> Inventory Service ----> Inventory DB
  |
  +-------------> Payment Service ------> Payments DB
                              |
                              v
                         External PSP
~~~

The local steps:

~~~text
Order transaction:
    INSERT Order(PENDING)
    COMMIT

Inventory transaction:
    Reserve SKU for order
    COMMIT

Payment transaction:
    INSERT Payment(PENDING)
    COMMIT
    Call PSP
    UPDATE Payment(AUTHORIZED)
    COMMIT

Order transaction:
    UPDATE Order(CONFIRMED)
    COMMIT
~~~

These are **multiple local transactions**, not a single global ACID transaction.

### 2.1. Failure after Inventory COMMIT

~~~text
Order              Inventory             Payment
  |                    |                     |
  | -- Reserve ------> |                     |
  |                    | COMMIT reservation  |
  | <--- RESERVED ---- |                     |
  |                                          |
  | ------------ Authorize ----------------> |
  |                                          | PSP REJECTED
  | <------------ REJECTED ------------------ |
  |
  ? Reservation already committed; how to roll back?
~~~

Order cannot issue a ROLLBACK on its own database connection to delete the reservation in Inventory. It must send a **new business action**, such as `ReleaseReservation`, which Inventory executes according to its own rules.

### 2.2. Failure after PSP authorization

~~~text
Order                 Payment                  PSP
  |                      |                      |
  | -- Authorize ------> |                      |
  |                      | -- Authorize ------> |
  |                      |                      | Approved
  |                      | <--- response lost X |
  | <----- timeout ----- X                      |
  |
  ? PSP has held the funds, but Order does not know.
~~~

If Order treats the timeout as a failure and creates a new payment, the system may authorize twice. If it immediately cancels the order on its own, the PSP may still be holding the funds. Local ACID in Order cannot solve **missing information about the state of an external side effect**.

### 2.3. Failure between database COMMIT and event publication

~~~text
Order Service
  |
  +-- INSERT Order(PENDING)
  +-- COMMIT Orders DB
  +-- Crash
  X-- Publish OrderCreated to Kafka
~~~

The database has the Order, but consumers do not know the event exists. If we reverse the order and publish before committing, an event may be processed by consumers even though the database transaction later rolls back.

This is the **dual-write problem**: writing to a DB and publishing a message are two independent side effects that do not automatically participate in a shared ACID transaction.

## 3. Why is `@Transactional` in Spring Boot not enough?

Spring provides transaction management through transaction managers. A service might declare:

~~~java
@Service
public final class CheckoutService {
    private final OrderRepository orderRepository;
    private final InventoryClient inventoryClient;
    private final PaymentClient paymentClient;

    @Transactional
    public void checkout(CheckoutCommand command) {
        Order order = orderRepository.save(
            Order.pending(command.orderId()));

        inventoryClient.reserve(order.id(), command.items());
        paymentClient.authorize(order.id(), command.amount());

        order.confirm();
    }
}
~~~

Many developers mistakenly assume that if `authorize` fails, Spring rolls back everything, including the reservation written by Inventory. **That is not what happens.**

In a typical JPA/SQL configuration, `@Transactional` manages the Order Service's transaction against the Orders DB. HTTP calls to Inventory and Payment do not participate in that transaction. Those services have their own connections, transaction managers, and commits.

When `PaymentClient` throws an exception:
- The Order transaction may roll back, depending on the exception and rollback rules.
- The Inventory transaction **may have already committed**.
- The PSP **may have already authorized the payment**.
- There is no default mechanism for Spring to send an effective rollback to those external systems.

### 3.1. Holding a transaction open across HTTP calls carries other risks

Keeping `@Transactional` open across network calls can cause:
- Database connections to be held for a long time.
- Row locks or snapshots to persist until the HTTP calls finish.
- A slow downstream service to lengthen the transaction and increase contention.
- A caller timeout that does not necessarily stop the downstream work.
- Deadlocks or connection pool exhaustion to become much more likely.

A practical principle is to **keep local transactions short**, focused on the service's own database operations; separate workflow orchestration and external I/O from critical transactions whenever the design allows.

### 3.2. A local transaction is still useful

We should not conclude that "Microservices do not use transactions." Each service still needs ACID to protect the data it owns.

Inventory can use a transaction to:
- Check and decrement available stock in a concurrency-safe manner.
- Write a reservation with a unique business key.
- Write an event intent into an outbox table.
- Commit all local changes together.

A Saga or workflow does not replace local ACID; it **relies on dependable local transactions** to compose a long-running process.

## 4. What happens when there are multiple databases?

Suppose the Order Service uses PostgreSQL, the Inventory Service uses MySQL, and Payments calls a PSP API. Each system manages its own commit log, locks, transaction IDs, and failure recovery.

~~~text
Transaction Manager A                Orders DB
        |                               |
        +-- BEGIN / UPDATE / COMMIT ---> |

Transaction Manager B                Inventory DB
        |                               |
        +-- BEGIN / UPDATE / COMMIT ---> |

External PSP
        |
        +-- Business API transaction (no shared SQL rollback)
~~~

No single local transaction manager has authority over all three systems. Even if every service uses the same database engine, having **multiple independent databases/connections/owners** still creates separate transaction boundaries.

Even within a single service with two `DataSource` instances, an atomic commit across both is not guaranteed simply because a method is annotated with `@Transactional`. You must know which transaction manager is selected and which resources actually participate.

### 4.1. Transaction boundaries must be explicitly described

When reviewing code with `@Transactional`, ask:
1. Which transaction manager is being used?
2. Which resources are enrolled in this transaction?
3. When does the commit actually happen?
4. Are there any HTTP, broker, email, or PSP calls inside it?
5. If the JVM crashes right after commit, what side effects remain unexecuted?
6. If a downstream service succeeds but the response is lost, how is the state verified?
7. Where are local invariants and global invariants protected?

If you cannot answer these questions, the annotation is not proof of cross-service correctness.

## 5. ACID does not automatically provide atomicity across the network

In a local transaction, the database can control and recover the state of the resources it manages. In a distributed environment, participants can:
- Lose connectivity with one another.
- Have different clocks and processing schedules.
- Commit and then crash before sending an acknowledgment.
- Receive the same request multiple times.
- Process messages late or out of order.
- Restart and replay at different times.

A coordinator can send a command, but **it cannot deduce the state of a side effect solely from a timeout**.

For example:

~~~text
t0 Order sends reserve(order-471)
t1 Inventory receives request
t2 Inventory commits reservation
t3 RESERVED response is lost
t4 Order times out

Observed at Order: undetermined.
Truth at Inventory: reservation already exists.
~~~

This is not a failure of local ACID: Inventory executed its transaction correctly. The problem is that the two services **do not share a single transactional conclusion in one atomic commit step**.

## 6. Data atomicity and workflow atomicity are two different things

Let us distinguish between them:

**Local data atomicity:** Within the Inventory DB, decrementing available stock and inserting a Reservation succeed together or roll back together.

**Global workflow consistency:** If Payment is rejected, eventually no reservation remains unnecessarily locking stock, and the Order is never treated as CONFIRMED.

Workflow consistency may require a sequence of operations with intermediate states:

~~~text
Order PENDING
      |
      v
Inventory RESERVED
      |
      v
Payment REJECTED
      |
      v
Release inventory
      |
      v
Order CANCELLED
~~~

Between `Payment REJECTED` and a successful `Release`, the system may be in an incomplete state. This is acceptable if business rules, deadlines, retries, and observability are clearly designed.

**Eventual consistency** means parts of the system can temporarily diverge and then converge through a deterministic mechanism; it does not mean "leave things broken and hope they fix themselves."

## 7. Patterns for guarantees across multiple services

| Pattern | Strengths | Limitations |
| --- | --- | --- |
| Single local DB transaction | Strong ACID within one DB | Does not cover external APIs or other DBs |
| Distributed transaction / 2PC | Can coordinate atomic commit across supporting resources | Coupling, availability impact, and operational complexity |
| Saga | Combines local transactions and compensations | Does not provide instantaneous global ACID rollback |
| Transactional outbox | Writes domain state + event intent atomically in one DB | Publication may duplicate; does not commit with a PSP |
| Inbox / idempotent consumer | Prevents duplicate side effects on message redelivery | Requires unique keys and valid state transitions |
| Reconciliation | Discovers true state when responses are ambiguous | Does not guarantee immediate results |
| TCC (Try-Confirm-Cancel) | Uses explicit reservations prior to confirmation | Requires all participants to support the protocol |
| Workflow orchestrator | Clear owner, timeline, and durable state machine | Must design recovery, idempotency, and compensation |

There is no single option that is automatically best for every problem. The decision depends on the required consistency level, latency, participant capabilities, number of services, and tolerance for intermediate states.

## 8. What does Two-Phase Commit (2PC) solve?

2PC is a protocol that coordinates commits across multiple supporting resource managers.

Simplified:

~~~text
Phase 1: PREPARE
Coordinator -> DB A: prepare
Coordinator -> DB B: prepare
Participants vote YES/NO; resources may be locked

Phase 2: COMMIT or ABORT
Coordinator -> DB A: commit or rollback
Coordinator -> DB B: commit or rollback
~~~

If all participants prepare successfully, the coordinator decides to commit. If any participant cannot prepare, the coordinator can decide to abort.

### 8.1. Why not use 2PC by default for every Microservice?

- Not every system supports the same distributed transaction protocol.
- HTTP APIs, email services, and many PSPs are not XA resources that participate in prepare/commit.
- Participants may have to hold locks/resources during the prepared phase.
- Coordinator failures and network partitions create in-doubt states and recovery dependencies.
- It increases availability coupling among participants.
- It is difficult to span team, cloud, vendor, and geographic region boundaries.
- Operations, monitoring, and transaction timeouts are complex.

2PC is not "impossible" in all cases. It can fit compatible XA resources under unified control when strict atomicity is required and its trade-offs are accepted. However, it is not the default behavior of `@Transactional` when calling multiple Microservices over HTTP.

### 8.2. XA/JTA is a specific tool, not magic

JTA/XA can coordinate supported resources; it requires configuring a transaction manager, XA drivers, recovery logs, and failure-state handling. If a participant is a PSP or a REST service that does not implement this protocol, it does not automatically join the transaction.

Even with 2PC across two databases, **actions outside the protocol**—such as an email already sent—cannot be rolled back intact simply by a COMMIT/ABORT.

## 9. Saga: composing local transactions into a workflow

A Saga organizes a sequence of local transactions, where each step performs an action and, when needed, has a **compensating action** to handle the effects of an earlier step.

An example process:

~~~text
T1: CreateOrder(PENDING)
          |
          v
T2: ReserveInventory
          |
          v
T3: AuthorizePayment
          |
          v
T4: ConfirmOrder

If T3 is REJECTED:
  C2: ReleaseInventory
  C1: CancelOrder
~~~

Each `T` or `C` is a business operation executed at the service that owns the data; it can be protected by local ACID and a business operation identity.

### 9.1. Compensation is not a SQL rollback

A refund is not undoing a capture transaction in the sense of erasing history. `ReleaseInventory` is not a `ROLLBACK` of a committed `ReserveInventory` transaction. Compensation is **a new business operation**:
- It can fail.
- It can be retried.
- It may require approval.
- It may not restore the exact initial state.
- It may be restricted by time windows or policy.

For example, an email already sent cannot be "pulled back from the inbox" via compensation. A shipment that has already left the warehouse may not be immediately cancellable. A Saga must identify which steps are compensatable and which represent a point that cannot be automatically undone.

### 9.2. Long-running workflows differ from ACID transactions

A Saga can maintain eventual invariants and bound intermediate states, but it does not guarantee that the entire system observes an atomic global snapshot at every instant. Users might see Order `PENDING` and Payment `AUTHORIZED` briefly before Order becomes `CONFIRMED`.

Therefore, statuses and UX should reflect reality rather than hiding intermediate states by reporting success prematurely.

## 10. Saga orchestration and choreography

### Orchestration

A coordinator decides the next step:

~~~text
Checkout Coordinator
   |
   +--> Order: create pending
   +--> Inventory: reserve
   +--> Payment: authorize
   +--> Order: confirm
   |
   +--> On failure:
         Inventory: release
         Order: cancel
~~~

Pros:
- The workflow has a clear owner.
- Step-by-step state is easy to inspect.
- Timeouts, retries, and compensations are easy to govern under a unified policy.

Cons:
- The coordinator can become a complex component.
- It requires durable state persistence, restart handling, duplicate reply handling, and workflow versioning.
- Placing all business rules inside the coordinator risks tight coupling across domains.

### Choreography

Services react to events:

~~~text
OrderCreated
     |
     v
Inventory reserves -> InventoryReserved
     |
     v
Payment authorizes -> PaymentAuthorized
     |
     v
Order confirms
~~~

Pros:
- Services react according to event contracts.
- No central workflow service is needed for every step.
- Can reduce direct orchestration coupling.

Cons:
- Harder to see the whole workflow when logic is scattered across many places.
- Event failures, ordering issues, and retries can produce hard-to-debug states.
- Requires clear rules on ownership, deadlines, timeouts, and compensation.

Both approaches must handle idempotency, event publication, recovery, and business invariants. Switching from HTTP to Kafka **does not automatically turn a workflow into an ACID transaction**.

## 11. Designing a state machine for checkout

An Order can have the following states:

| State | Meaning |
| --- | --- |
| CREATED | Order newly accepted |
| PENDING_INVENTORY | Waiting for inventory reservation |
| PENDING_PAYMENT | Inventory reserved, waiting for payment verification |
| CONFIRMED | Evidence confirms all required conditions are satisfied |
| CANCELLING | Releasing resources / executing compensations |
| CANCELLED | Cancellation flow completed according to rules |
| NEEDS_RECONCILIATION | Outcome is undetermined |
| MANUAL_REVIEW | Cannot be resolved automatically |

An invariant:

~~~text
Order.CONFIRMED
  implies InventoryReservation = RESERVED
  and PaymentAuthorization = AUTHORIZED
~~~

This invariant must be enforced via state transition guards, not merely by checking that "two HTTP calls returned 200," since responses can arrive late, duplicated, or get lost.

### 11.1. Do not force every state to be immediately synchronous

When Payment is `AUTHORIZED` but the response is lost, Order may remain `PENDING_PAYMENT` or `NEEDS_RECONCILIATION`. This is more accurate than reporting `REJECTED`, creating a new payment, or marking `CONFIRMED` without evidence.

The client can be given a message such as:
- "Payment is being processed, please check back shortly."
- Return an operation ID for status polling.
- Avoid forcing the client to re-click a non-idempotent command.

## 12. Transactional outbox and the DB–Broker gap

A common design:

~~~java
@Transactional
public void createOrder(CreateOrderCommand cmd) {
    orderRepository.save(Order.pending(cmd.orderId()));
    kafkaTemplate.send("orders", new OrderCreated(cmd.orderId()));
}
~~~

There are two problems:
1. If the database commits but the message is not acknowledged by the broker, the event can be lost.
2. If the broker receives the event but the DB transaction subsequently rolls back, consumers may process a nonexistent Order.

A transaction annotation does not automatically commit atomically with a broker unless a specific protocol/guarantee is configured; mechanisms that "synchronize" a transaction with a broker still require understanding failure windows and should not be assumed to provide end-to-end atomicity.

### 12.1. Outbox

Within the same local DB transaction, write both domain state and the intent to publish an event:

~~~sql
BEGIN;

INSERT INTO orders (id, status)
VALUES ('order-471', 'PENDING');

INSERT INTO outbox_events (
  event_id, aggregate_id, event_type, payload, status
) VALUES (
  'evt-471', 'order-471', 'OrderCreated',
  '{"orderId":"order-471"}', 'NEW'
);

COMMIT;
~~~

A relay or CDC reads outbox records and publishes them:

~~~text
Orders DB
  |
  +--- orders table
  |
  +--- outbox table
           |
           v
      Outbox relay
           |
           v
          Broker
           |
           v
      Downstream consumers
~~~

After commit, if the process crashes, the outbox record still exists so the relay can recover. That is the core strength of the outbox pattern.

### 12.2. Outbox does not mean exactly-once message delivery

The relay can publish an event and then crash before marking it as sent. After restarting, the same event may be published again.

Therefore, consumers must be idempotent:
- Use an `eventId` or business `operationId`.
- Write an inbox/dedup record with a unique constraint.
- Protect business state inside a local transaction.
- Tolerate late, duplicate, and out-of-order events per the contract.

The outbox guarantees **not losing the intent to publish an event after a local commit**, rather than making downstream services commit in the same transaction.

## 13. Inbox and idempotent consumer

Suppose Inventory receives `OrderCreated` twice due to broker redelivery.

If the handler only does:

~~~text
on OrderCreated:
  available_stock -= qty
  insert reservation
~~~

receiving it twice can decrement stock twice. The handler must be keyed by a business intent, e.g., `reservationKey = orderId + sku + purpose`.

An example schema:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE reservations (
    reservation_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    UNIQUE (order_id, sku)
);
~~~

The handler must process duplicates within the same local transaction:
1. Claim the event ID or reservation key using a unique constraint.
2. Check stock and business rules.
3. Insert the reservation and update stock.
4. Commit.
5. Acknowledge the message after the local commit according to broker semantics.

If the consumer crashes after committing and before acknowledging, the broker may redeliver; the unique constraint and state machine prevent duplicate side effects.

### 13.1. EventId does not replace business idempotency

Two different `eventId`s can represent the same business intent if an upstream service retries improperly. Thus, protect both:
- Message deduplication by `eventId`.
- Business deduplication by `orderId`/reservation purpose.
- Protection against unintended payload changes under the same identity.

Constraints must fit the domain; do not assume each order has only one SKU or one reservation if the business supports multiple line items.

## 14. Idempotency for synchronous APIs

If Order calls Payment and hits a timeout, Payment may have already authorized. Retries must use **the same operation identity** if the contract permits.

~~~http
POST /payment-authorizations
Idempotency-Key: order-471-authorize-v1
Content-Type: application/json

{
  "orderId":"order-471",
  "amountMinor":159900,
  "currency":"VND"
}
~~~

The Payment service needs to:
- Scope the key by tenant/merchant and operation.
- Store a request fingerprint to detect key reuse with a different payload.
- Claim the key atomically; concurrent requests with the same key must produce at most one side effect.
- Return the stored result or `PENDING` for retries.
- Expose a status query endpoint by key/operation ID.
- Use a stable reference when calling the PSP if the provider supports it.
- Maintain sufficient retention and unique business constraints.

Do not generate a new key on every retry. Do not treat a timeout as a `REJECTED` outcome.

### 14.1. Unknown outcome is a real state

~~~text
Request sent
   |
   +-- Response success ------------> SUCCEEDED
   +-- Business rejection ----------> REJECTED
   +-- Timeout / reset -------------> UNKNOWN
                                         |
                                         v
                                    RECONCILING
                                     /  |   \
                                    v   v    v
                               SUCCEEDED REJECTED UNRESOLVED
~~~

If a PSP query returns `NOT_FOUND` from an eventually consistent system, you cannot necessarily conclude the transaction never happened. You must understand the provider contract, webhooks, merchant references, and audit/reconciliation processes.

## 15. Reconciliation resolves undetermined states

Reconciliation is the process of cross-checking authoritative data sources to determine whether a side effect occurred and bring the system to a valid state.

For example, when the Payment Service misses a PSP response:
1. Record Payment as `UNKNOWN` with a fixed operation ID.
2. Send a status query to the PSP using the merchant reference.
3. Process signed, replay-protected webhooks.
4. If the PSP confirms `AUTHORIZED`, record the authoritative result.
5. If the PSP confirms `DECLINED`, record the business rejection.
6. If still `UNKNOWN`, schedule inquiry retries with backoff.
7. Beyond automatic limits, create a manual review case and audit trail.

Not every distributed failure can be resolved by retrying blindly. If funds were already captured but the internal DB failed to record the result, retrying a `capture` command could charge the customer twice. **You must know whether you are retrying a lookup or retrying a side effect.**

### 15.1. Compensation can also be UNKNOWN

Order asks Inventory to `ReleaseReservation` and times out. Inventory may have already released successfully. If the coordinator sends another non-idempotent release command, available stock could be incremented twice.

Therefore, compensating actions also require:
- Operation identity.
- Business state guards.
- Idempotency.
- Status queries and reconciliation.
- Retry budgets, deadlines, and monitoring.

## 16. TCC: Try–Confirm–Cancel

TCC splits a business operation into three phases supported by participants:

- **Try:** reserve resources using a reservation with a TTL or conditions.
- **Confirm:** finalize use of the reserved resources.
- **Cancel:** release the reservation.

~~~text
Order Coordinator
   |
   +-- Inventory.TryReserve(orderId, qty)
   +-- Payment.TryAuthorize(orderId, amount)
   |
   +-- If all eligible:
   |      Inventory.Confirm
   |      Payment.Confirm
   |
   +-- If failed:
          Inventory.Cancel
          Payment.Cancel/void
~~~

TCC makes reserved resources and final decisions explicit in domains that support it. However:
- Not every PSP or external system has a suitable Try/Confirm/Cancel interface.
- Confirm or Cancel calls can time out.
- Reservation TTLs can expire between steps.
- Duplicates, concurrency, and recovery still need to be managed.
- It is still not a global SQL ACID transaction.

TCC fits domains with clear "hold/reserve/confirm" semantics, rather than being an automatic solution for every service.

## 17. Business invariants and consistency boundaries

Not all data requires global strong consistency. Invariants should be classified.

### 17.1. Invariants that should stay within one owner/local transaction

Examples:
- Total reserved units must not exceed available inventory.
- One payment operation ID must not be captured twice.
- An order state transition must obey valid transition rules.
- A ledger entry must have a unique key and balance per business rules.

Keep decisions requiring strong atomicity inside the service that owns the data and its local database transaction whenever feasible.

### 17.2. Invariants that can be enforced across a workflow

Examples:
- Order transitions to `CONFIRMED` only after evidence of `InventoryReserved` and `PaymentAuthorized`.
- If `PaymentRejected`, the reservation must eventually be released or handled manually.
- If `OrderCancelled` occurs after authorization, held funds must be voided per policy.
- Projections may lag behind without corrupting critical decisions.

The key is defining **when** an invariant must hold: before returning success, eventually within a deadline, or at all times. You cannot test "eventually" without defining a timeout and completion criteria.

## 18. Isolation and cross-service races

Even when each service has local ACID, distributed race conditions can still occur.

Examples:
- Two checkout attempts for the same cart.
- A `PaymentAuthorized` event arriving after `OrderCancelled`.
- An `InventoryReserved` event replayed after a cancellation.
- A customer changing the delivery address while Shipping is creating the shipment label.

An Order state machine needs guards:

~~~text
PENDING_PAYMENT + PaymentAuthorized -> CONFIRMED
CANCELLED + PaymentAuthorized       -> handle late payment/void
CONFIRMED + duplicate PaymentAuthorized -> no-op
~~~

State transitions should be executed atomically using version or state conditions:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE id = :id
  AND status = 'PENDING_PAYMENT'
  AND version = :expected_version;
~~~

If the updated row count is 0, do not automatically assume the operation failed; read the latest state and decide on idempotent/no-op/reconciliation handling per contract.

**Sagas do not automatically solve races.** You need domain state guards, versioning, idempotency, and an event ordering strategy.

## 19. Spring Boot example: separating local transactions from orchestration

A port-oriented design:

~~~java
public record CheckoutCommand(
    String orderId,
    String customerId,
    long totalMinor
) {}

public enum CheckoutState {
    PENDING_INVENTORY,
    PENDING_PAYMENT,
    CONFIRMED,
    CANCELLING,
    CANCELLED,
    NEEDS_RECONCILIATION
}

public interface InventoryPort {
    ReservationResult reserve(
        String operationId, String orderId);
    ReservationResult getStatus(String operationId);
    void release(String releaseOperationId, String reservationId);
}

public interface PaymentPort {
    PaymentResult authorize(
        String operationId, String orderId, long amountMinor);
    PaymentResult getStatus(String operationId);
}
~~~

Order Service can use local transactions to save state and events/outbox records:

~~~java
@Service
public class OrderStateService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderStateService(
        OrderRepository orders,
        OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void createPending(CheckoutCommand cmd) {
        Order order = Order.pending(
            cmd.orderId(), cmd.customerId(), cmd.totalMinor());
        orders.save(order);
        outbox.save(OutboxEvent.orderCreated(order.id()));
    }

    @Transactional
    public void markInventoryReserved(
            String orderId, String reservationId) {
        Order order = orders.findByIdForUpdate(orderId);
        if (order.isAlreadyInventoryReserved(reservationId)) {
            return;
        }
        order.onInventoryReserved(reservationId);
        outbox.save(OutboxEvent.inventoryStateChanged(orderId));
    }
}
~~~

This is an architecture-oriented example, not complete ready-to-run source code. `Order`, repositories, DTOs, event factories, and locking methods must be implemented according to the domain. The key is that local transactions **only manage changes owned by the Order Service**.

### 19.1. Coordinator operates outside long-running transactions

A coordinator or durable workflow engine can:
1. Persist the checkout intent under an operation ID.
2. Send a `ReserveInventory` command with a stable idempotency key.
3. Wait for or query the reservation status.
4. If `RESERVED`, send `AuthorizePayment` with its own identity.
5. When `AUTHORIZED`, transition Order to `CONFIRMED` in a local transaction.
6. If `REJECTED`, orchestrate `ReleaseInventory` and then `CANCELLED`.
7. If `UNKNOWN`, persist the state and run reconciliation.

Do not hold a database transaction open across all HTTP calls. The coordinator must persist durable state, timers, and retries; if it restarts mid-flow, it can resume from its checkpoint without creating duplicate side effects.

### 19.2. `@Transactional` in Inventory protects only Inventory

~~~java
@Service
public class ReserveInventoryUseCase {
    private final StockRepository stock;
    private final ReservationRepository reservations;
    private final OutboxRepository outbox;

    @Transactional
    public ReservationResult reserve(ReserveCommand cmd) {
        Reservation existing =
            reservations.findByBusinessKey(cmd.operationId());

        if (existing != null) {
            return ReservationResult.from(existing);
        }

        boolean ok = stock.tryReserveAtomically(
            cmd.sku(), cmd.quantity());

        if (!ok) {
            return ReservationResult.rejected("OUT_OF_STOCK");
        }

        Reservation reservation =
            reservations.save(Reservation.reserved(cmd));
        outbox.save(OutboxEvent.reservationCreated(reservation));
        return ReservationResult.reserved(reservation.id());
    }
}
~~~

This code illustrates the basic logic. Checking `existing` and then inserting must be protected by a unique constraint/atomic claim to prevent race conditions between two concurrent requests. `tryReserveAtomically` must ensure no overselling under concurrency; do not simply read available stock and perform an unlocked update.

A production system must also handle quantities, multi-SKU reservations, rollback if insertion fails, and proper business key scoping.

## 20. Why an HTTP timeout does not mean the transaction rolled back

A remote service can `COMMIT` before attempting to send its response:

~~~text
Order client                  Inventory server
    |                                |
    |--- reserve ------------------> |
    |                                | BEGIN
    |                                | UPDATE stock
    |                                | INSERT reservation
    |                                | COMMIT
    | <------ response lost --- X    |
    |                                |
    | Timeout                        |
~~~

Order only knows it did not receive a response. It does not know whether:
- The request never arrived.
- The server committed.
- The server is still processing.
- The response was sent and lost.

At this point, the accurate outcome state is `UNKNOWN`, not `FAILED`. A status query endpoint by operation ID can help:

~~~http
GET /reservations/by-operation/order-471-reserve-v1
~~~

If it authoritatively returns `RESERVED`, Order can proceed. If `NOT_FOUND`, you must understand the endpoint's consistency and retention; a 404 from a lagging read replica does not always prove the side effect never occurred.

## 21. Event delivery and event ordering

A broker-based system can provide:
- At-most-once delivery in certain configurations.
- At-least-once delivery, which is quite common.
- Exactly-once mechanisms scoped to specific broker/stream processing boundaries.

Do not interpret a broker's "exactly-once" guarantee as **exactly-once business side effects across databases, HTTP, and PSPs**. Consumers still need deduplication and business constraints.

### 21.1. Duplicate events

An `OrderCreated` event can arrive twice. Inventory must rely on a reservation business key so it does not deduct stock a second time.

### 21.2. Late events

`PaymentAuthorized` arrives after `OrderCancelled`. Order needs transition rules to handle late payments and possibly trigger void/reconciliation, rather than reopening the Order if the business forbids it.

### 21.3. Out-of-order events

`OrderUpdated` version 7 can be consumed before version 6 due to partitioning or retries. You need versions/sequences and a handling policy:
- Ignore stale events.
- Wait/retry for missing events.
- Rebuild the projection from the authoritative source.
- Use per-key ordering if supported by the broker and appropriate.

Do not rely on wall-clock timestamps across multiple services as an absolute global ordering without supporting mechanisms.

## 22. Data boundaries and ownership

If Ordering and Inventory write to the same database/set of tables, they can share technical transactions, but doing so erodes ownership boundaries and deployment independence.

Microservices typically favor:
- Each service owning its data and business invariants.
- Services communicating via APIs or integration events with explicit contracts.
- Read models/projections built separately for query needs.
- Not relying on cross-service JOINs/FKs to guarantee global atomicity.
- Not using a shared DB transaction to mask long-lived business coupling.

This is an **architectural trade-off**. If an invariant genuinely requires strong atomic transactions across tightly coupled steps that cannot be compensated, it may be better to keep them in the same bounded context/service/database rather than splitting prematurely just to have more Microservices.

## 23. When should you NOT split a transaction across multiple services?

A sign of a misplaced boundary is when two business capabilities must:
- Commit or roll back together on every request.
- Hold shared locks to maintain an invariant.
- Always be deployed and tested as a single unit.
- Continuously make synchronous back-and-forth calls inside a small business transaction.
- Lack valid compensations or an acceptable convergence window.

For example, a ledger rule requires debit and credit entries to balance **immediately within one transaction**. A Ledger Service owning the entire invariant and using local ACID is likely more appropriate than splitting debit and credit into two services calling each other over HTTP.

Split services by ownership/bounded context and consistency requirements, not by table names or class counts.

## 24. Compensation and irreversible operations

Not every step has a simple compensation.

| Side effect | Common compensation | Limitations |
| --- | --- | --- |
| Reserve inventory | Release reservation | Reservations may expire; requires idempotency |
| Authorize funds | Void authorization | PSP has specific policies and time windows |
| Capture funds | Refund | Incurs fees, delays, and audit; unlike rollback |
| Create shipment label | Cancel label | Not possible once handed over to carrier |
| Send email | Send correction email | Cannot retract an email already read |
| Write audit | Write correction entry | Cannot erase published history |

Identify the **pivot transaction**: the step beyond which undoing is difficult or impossible, such as handing a parcel over to a carrier. Before the pivot, many actions can use reservation/cancel. After the pivot, the flow may require different compensating business processes, manual intervention, or refunds.

### 24.1. Do not hide partial failures

If a refund or release fails, do not report the workflow as fully `CANCELLED` while resources remain unreleased. Use states like `CANCELLING`, `COMPENSATION_PENDING`, or `MANUAL_REVIEW` and monitor them.

Correctness sometimes means **explicitly identifying and managing incomplete states**, rather than pretending every step rolled back cleanly.

## 25. Designing timeouts, retries, and deadlines

Each Saga step should have:
- A stable operation ID.
- A per-call timeout.
- A semantically appropriate retry policy.
- An overall workflow deadline or business SLA.
- Backoff and jitter.
- Maximum attempts.
- Status query/reconciliation.
- Dead-letter/manual review when automatic recovery fails.

Do not give every step a 30-second timeout while holding a local transaction open throughout. Separate **time spent waiting for a response** from **time allowed for the business process to complete**.

For example:
- An HTTP checkout request can return `202 PENDING` after a short wait.
- Payment reconciliation can continue asynchronously afterward.
- The UI polls `GET /checkout-operations/{id}`.
- If a late `AUTHORIZED` result is discovered, the system finalizes or voids based on Order state and policy.

### 25.1. Retry amplification

If the client, gateway, Order, and Payment each retry three times, load on the PSP can multiply dramatically. Designate a single retry owner, propagate deadlines, and enforce retry budgets, rate limits, and circuit breakers where appropriate.

A circuit breaker reduces load on a failing downstream service, but it does not confirm the outcome of previously sent commands.

## 26. Structure of a durable workflow record

A coordinator can persist:

~~~text
checkout_operations(
    operation_id,
    order_id,
    state,
    inventory_operation_id,
    reservation_id,
    payment_operation_id,
    payment_id,
    attempt_count,
    last_error,
    next_retry_at,
    deadline_at,
    version,
    created_at,
    updated_at
)
~~~

Protections needed:
- An operation ID is never reused for a different intent.
- Every state transition is atomic via version or row lock.
- Progress is not lost across restarts.
- Commands/outbox entries are created in the same transaction as state changes.
- An owner/timer exists to handle stalled operations.
- Enough references are stored to query upstream/downstream when the outcome is `UNKNOWN`.
- Unnecessary secrets or PII are not stored.

If all steps live only in the memory of an HTTP controller, a process crash wipes out recovery context.

## 27. Security and business correctness

Distributed transactions also involve access control:
- Every command must authenticate the service identity/caller properly.
- Idempotency keys must be scoped by tenant/merchant and operation.
- Do not allow querying another tenant's payment solely because a key is supplied.
- Internal events must not be blindly trusted without authentication/authorization and provenance.
- Financial data requires audit trails, amount/currency reconciliation, and immutable references.
- Do not log card numbers, credentials, or unnecessary personal data.
- Compensation must only execute when state and business permissions allow.

A state machine that is concurrency-safe but lacks authorization can still produce invalid transactions.

## 28. Observability for distributed steps

Store and propagate:
- Global `checkoutOperationId`.
- `OrderId` and business resource IDs.
- Inventory `reservationOperationId`.
- Payment `operationId` and PSP merchant reference.
- Event ID, causation ID, and correlation ID.
- Trace ID for each attempt.
- Current workflow state and version.
- Retry count, last observed error, deadline, and `nextReconcileAt`.

Key metrics:
- Count and stall age of `PENDING`/`UNKNOWN` sagas.
- Completion, cancellation, compensation, and manual review rates.
- Number of duplicate commands/events prevented.
- Timeout rate per dependency.
- Duration from `OrderCreated` to `CONFIRMED`/`CANCELLED`.
- Outbox backlog and publish latency.
- Inbox dedup rate, DLQ count, consumer lag.
- Business invariant violations, such as confirmed orders missing payment or double reservations.

Do not attach every order ID as a metric label, as this causes unbounded cardinality growth. Logs/traces/audits may contain IDs subject to appropriate access control and retention policies.

## 29. Time-based failure testing

A distributed system needs fault injection at the exact hard points.

### Case 1 — Order DB commits, process crashes before publish

Expectation: outbox preserves the event intent, relay recovers; Inventory receives the command after restart.

### Case 2 — Inventory commits, response is lost

Expectation: Order keeps `UNKNOWN`, queries reservation status or retries with the same idempotency key; does not decrement stock twice.

### Case 3 — PSP approves payment, response is lost

Expectation: Payment reconciles via stable reference; Order does not create a new payment or falsely report `REJECTED`.

### Case 4 — Broker redelivers OrderCreated

Expectation: Inbox and unique reservation business key prevent duplicate reservations.

### Case 5 — PaymentRejected, but ReleaseInventory times out

Expectation: coordinator keeps `COMPENSATION_PENDING`/`UNKNOWN`, queries release status, and does not increment stock twice.

### Case 6 — PaymentAuthorized event arrives after OrderCancelled

Expectation: state transition from `CANCELLED` is guarded; late authorization is handled via void/reconciliation per policy, not automatically `CONFIRMED`.

### Case 7 — Coordinator restarts mid-flow

Expectation: durable workflow state and timers resume from the exact checkpoint without issuing a new business intent.

### Case 8 — Two checkout requests for the same order ID

Expectation: operation uniqueness and atomic claim prevent two independent workflows from creating duplicate payments/reservations.

### Case 9 — One downstream outage

Expectation: timeouts, circuit breakers, and retry budgets prevent the whole system from hanging; the workflow has a recovery owner.

### Case 10 — Event backlog and replay

Expectation: consumer idempotency, version handling, and reconciliation bring projections to a consistent state.

### Case 11 — Manual review

Expectation: transactions with unknown PSP results past the deadline are detected, audited, and never silently vanish.

### Case 12 — Release rollback

Expectation: old and new code both understand workflow states/events existing during the transition, without stranding in-flight sagas.

Evaluate against **business invariants** rather than HTTP status codes alone: no two payment captures for one intent, no overselling, no confirming orders without evidence, no lost compensations, and no forgotten `UNKNOWN` workflows.

## 30. Common misconceptions

**"With `@Transactional`, every call inside the method rolls back."** False. It typically protects resources of the local transaction manager, not HTTP calls or PSPs.

**"Every service is ACID, so the whole system is ACID."** False. Global invariants can be violated while every local DB remains consistent.

**"Just call the APIs in the right order."** Insufficient. Networks time out, responses get lost, and processes crash between calls.

**"Switching to Kafka makes it atomic."** False. Message delivery, DB commits, and external side effects still have failure windows.

**"Outbox guarantees exactly-once delivery."** Not necessarily. A relay can publish duplicates; consumers still need idempotency.

**"Saga rolls back everything like a SQL transaction."** False. Compensation is a separate business action that can fail and may not undo completely.

**"Retrying on timeout is always safe."** False for commands with side effects lacking stable keys, unique constraints, or status queries.

**"2PC is always the best solution."** Not necessarily; it requires supporting participants and accepting trade-offs in coupling, locks, recovery, and availability.

**"Eventual consistency means no rules are needed."** On the contrary, convergence windows, invariants, and recovery paths must be explicitly defined.

**"A global trace ID is enough to prevent duplicates."** Trace IDs help observability, not replace business operation IDs, idempotency, and unique constraints.

**"If compensation fails, just mark it CANCELLED."** That hides unreleased resources. Incomplete compensation states must be tracked.

**"Splitting services smaller is always better."** If an invariant requires strong ACID and cannot be split into a workflow, keeping that step in a single owner/service may be better.

## 31. Architecture checklist

Before deploying a workflow across multiple services:

- [ ] Which services own the data and business invariants?
- [ ] Where do local transactions sit and when do they commit?
- [ ] Are there any HTTP/broker/PSP side effects outside local transactions?
- [ ] Must global invariants hold immediately or eventually within a window?
- [ ] If strong atomicity is required, should the invariant stay inside one service?
- [ ] Is distributed transaction/2PC, Saga, or TCC needed? Why?
- [ ] Does the Saga have an owner, durable state, deadlines, and retry budget?
- [ ] Does every command have a stable operation ID and idempotency semantics?
- [ ] Are local business actions and outbox intents in the same DB transaction?
- [ ] Do consumers handle duplicate, late, and out-of-order events?
- [ ] Is there status inquiry/reconciliation for every critical external side effect?
- [ ] Does every compensation have an identity, retry/reconcile path, and dedicated state?
- [ ] Are races and state transitions protected by unique constraints/versions?
- [ ] Is there a plan for process crashes after commit but before response/publish?
- [ ] Are long-running local DB transactions avoided across network calls?
- [ ] Are metrics, alerts, and manual review in place for stalled workflows?
- [ ] Are `PENDING`/`UNKNOWN` states accurately reflected in the API/UI?
- [ ] Has fault injection been tested at every boundary between local commits and messages?
- [ ] Are app/event versions compatible during rolling deployments?
- [ ] Are proper auditing and authorization enforced on transaction data?

## 32. Practice exercises

### Exercise 1 — Local rollback and inventory

Order Service opens `@Transactional`, calls `Inventory.reserve` successfully, and then `Payment.authorize` returns `REJECTED`. The Order transaction rolls back.

**Question:** Does the Inventory reservation automatically roll back? What must be done?

**Hint:** No. Inventory committed in its own DB. Order must orchestrate an idempotent `ReleaseReservation` and verify the compensation status.

### Exercise 2 — Lost response after PSP approval

Payment Service calls the PSP; the PSP approves, but the response is lost.

**Question:** Can Payment be marked `FAILED` and a new intent authorized?

**Hint:** No. Persist `UNKNOWN`, query the PSP via stable reference, handle webhooks, keep the existing idempotency key, and reconcile before creating any new side effect.

### Exercise 3 — DB committed, Kafka not yet published

Order is saved in the DB, and the process crashes before sending `OrderCreated`.

**Question:** Why doesn't `@Transactional` save you here? What should be used?

**Hint:** The DB and broker are two independent resources. A transactional outbox stores the event intent within the same local commit; a relay publishes it afterward, and consumers are idempotent.

### Exercise 4 — Duplicate event

Inventory receives `OrderCreated` twice due to broker redelivery.

**Question:** How do you avoid reserving stock twice?

**Hint:** Inbox/`eventId` deduplication, a reservation business key with a unique constraint, and an atomic local transaction.

### Exercise 5 — Late event

Order is already `CANCELLED`; an old `PaymentAuthorized` event arrives later.

**Question:** Can Order be transitioned to `CONFIRMED`?

**Hint:** Not automatically. The state machine needs guards; reconcile/void the payment per policy and audit the late event.

### Exercise 6 — 2PC trade-offs

Three systems consist of Orders PostgreSQL, Inventory MySQL, and a REST PSP. The team wants to use XA/2PC for all three.

**Question:** Does this solution cover the PSP?

**Hint:** Only if the PSP actually participates in a compatible protocol; a typical payment REST API does not join prepare/commit. Consider Saga/TCC/reconciliation instead.

### Exercise 7 — Service boundaries

A transfer flow requires debit and credit to balance immediately, without letting one side commit and compensating minutes later.

**Question:** Should debit and credit be split into two services using a Saga?

**Hint:** Re-examine the bounded context; keeping ledger postings inside the same service/database transaction may be better to enforce the strong invariant, then publishing integration events for other domains.

### Exercise 8 — Compensation timeout

After `PaymentRejected`, the coordinator sends `ReleaseReservation` and times out. Inventory may have already released.

**Question:** What is the next step?

**Hint:** Keep compensation as `UNKNOWN`, query status by release operation ID, or retry idempotently with the same key; do not add stock a second time.

## 33. Conclusion

ACID is a strong foundation for local database transactions, but **the scope of ACID does not automatically extend across service, database, broker, and third-party boundaries**. Multiple local COMMITs can succeed or fail at different times; a network call with a lost response cannot determine the business outcome; rolling back in one place does not undo committed side effects elsewhere.

Designing distributed transactions must start from **business invariants and data ownership**, then choose appropriate mechanisms: keep strong invariants in a single local transaction when possible; use Saga/TCC for multi-step workflows; use transactional outbox so event intents are not lost; use idempotency/inbox to prevent duplicates; use reconciliation and compensation to recover from failures; and track `UNKNOWN` states until a definitive conclusion is reached.

Core principle: **a reliable local transaction is a building block for a distributed workflow, not a promise that the entire workflow will be atomic.** Design explicit intermediate states, recovery paths, and consistency evidence rather than expecting `@Transactional` to control all Microservices.
