# Local Transaction Boundaries and Invariant Rules in Microservices

## 1. Purpose and context

When building microservices, splitting a system into independent services turns **data boundaries** and **transaction boundaries** into two of the most critical architectural decisions. In a monolithic application using a single database, a developer can open a transaction and update multiple tables before committing. Once a system is divided by bounded contexts, each service typically owns its own data, so you cannot simply rely on one ACID transaction to update state across all services.

For example, when a user places an order:

- Order must record the order.
- Inventory must reserve stock.
- Payment must authorize payment.
- Shipping must create a shipment request once prerequisites are met.

If all four responsibilities reside in different services and databases, **an order placement command no longer maps to a single SQL transaction**. Each service protects its own data with local transactions, while the overall process must accommodate intermediate states, partial failures, retries, and cross-service coordination.

This lesson focuses on two questions:

1. **Which invariant rules must hold immediately at commit time, and who owns them?**
2. **Which changes belong inside a local transaction, and which steps require coordination via cross-service contracts rather than stretching transactions over the network?**

A sound design does not necessarily mutate every state across the system at the exact same instant. It clarifies which states must commit atomically, which may become consistent later, and how the system recovers when a step fails.

### After this lesson, readers can

1. Distinguish local ACID transactions, invariants, aggregates, distributed workflows, and eventual consistency.
2. Define transaction boundaries based on data ownership and aggregate consistency boundaries.
3. Distinguish business invariants from input validation, technical limits, and workflow policies.
4. Select appropriate database mechanisms to protect invariants under concurrent requests.
5. Define transaction boundaries in Java/Spring Boot applications without holding locks across HTTP calls or message brokers.
6. Design idempotency, outbox/inbox, and sagas for multi-service processes.
7. Analyze pre-/post-commit crashes and uncertain failure outcomes.
8. Establish testing criteria, monitoring, and design choices when invariants span bounded contexts.

## 2. Foundational concepts

### 2.1. What is a local transaction?

A **local transaction** is a group of operations that a data management system supports committing or rolling back within a defined boundary. In relational databases, an ACID transaction typically provides:

- **Atomicity:** operations in the same transaction either commit as one unit or roll back under database guarantees.
- **Consistency:** defined and enforced constraints hold after valid transactions; databases do not automatically understand business rules unless encoded by the application.
- **Isolation:** concurrent transactions observe and affect one another according to the configured isolation level.
- **Durability:** committed data persists according to the storage system's guarantees and configuration.

A local transaction in Inventory can update the stock table, write a reservation, and insert an outbox record **if they share the same transactional resource/transaction manager**. It does not automatically cover state in the Order database, Payment's HTTP response, or sent emails.

### 2.2. What is an invariant?

An **invariant** is a business condition that must always hold true at designated points in a domain. Examples:

- Inventory cannot reserve more stock than is available.
- One `reservationId` must not produce two active reservations with duplicate effect.
- The finalized order total must equal the sum of its lines and valid adjustments under rounding rules.
- An order must not jump directly from `CANCELED` to `SHIPPED` if the state machine forbids it.
- An account must not spend beyond its limit under the committed balance model.
- A payment attempt must not be marked captured multiple times for the same business command.

"Always true" must be tied to a **time scope**. A local invariant may have to hold at every database commit. A process invariant such as "a paid order will eventually be shipped or refunded" may be an **eventual** obligation; in between steps, `Pending`/`Compensating` states remain valid.

### 2.3. An aggregate is the domain consistency boundary

In Domain-Driven Design, an **aggregate** is a cluster of domain objects with a root and invariants that must stay consistent within that boundary. Instead of letting code everywhere mutate fields directly, changes go through meaningful behaviors, such as:

- `Stock.reserve(quantity)`
- `Order.confirm(paymentReference)`
- `CreditAccount.debit(amount)`
- `Reservation.release(reason)`

Aggregate roots reject invalid state transitions. However, **aggregates do not replace database transactions and concurrency controls**. Two concurrent requests can read the same valid state and both write invalid values unless protected by locks, versions, conditional updates, or constraints.

An aggregate does not have to map 1:1 to a single table. One aggregate may span multiple tables in the same datastore; the deciding factor is which rules require atomic protection.

### 2.4. Distinguishing three scopes

| Scope | What does it protect? | Example |
| --- | --- | --- |
| Domain invariant | Valid rules and state transitions | No over-reservation, no negative balance |
| Local transaction | Commit/rollback of local writes | Stock + reservation + outbox commit together |
| Cross-service process | Business progression across transactions | Order Pending → Inventory Reserved → Payment Authorized |

Good design keeps **atomic invariants within the same owner/local transaction**, while cross-service workflows maintain explicit states, reliable messaging, and partial-failure recovery.

## 3. Why do microservice boundaries relate to transaction boundaries?

Splitting services by package or container while sharing tables and a single shared transaction manager tightly couples services to each other's schemas, deployment pace, and availability.

Example:

```mermaid
flowchart LR
    Order["Order Service"] --> DB[("Shared SQL DB")]
    Inventory["Inventory Service"] --> DB
    Payment["Payment Service"] --> DB
    Order -. "Direct UPDATE stock" .-> DB
```

In this model, Order can update Inventory tables directly, bypassing stock checks, events/audits, and data ownership. Though split into three processes at runtime, data and rules remain unisolated.

A clearer model:

```mermaid
flowchart LR
    O["Order Service"] --> ODB[("Order DB")]
    I["Inventory Service"] --> IDB[("Inventory DB")]
    P["Payment Service"] --> PDB[("Payment DB")]
    O -->|"ReserveStock command"| I
    O -->|"AuthorizePayment command"| P
    I -. "StockReserved / Rejected" .-> O
    P -. "PaymentAuthorized / Declined" .-> O
```

Conditions:

1. Each owner decides and writes its own authoritative data.
2. No direct SQL paths exist for other services to `UPDATE` internal tables.
3. Each use case commits using an appropriate local transaction.
4. Services interact via command/query APIs or domain events with clear versions and semantics.
5. Cross-service workflows never assume simultaneous commits or atomic rollback across databases.

This also holds when services share one PostgreSQL server using separate schemas and **runtime roles**: without cross-table grants, ownership is enforced at the database layer. Database-per-service is a helpful deployment model, but ownership matters more than forcing a separate physical server per service.

## 4. Find invariants first, choose transactions second

A common architectural mistake is starting with "which service should own the transaction?" instead of "which rules must hold at commit time?"

### 4.1. Invariant catalog for an e-commerce system

| Rule | Proposed owner | When it must hold | Protection mechanism |
| --- | --- | --- | --- |
| Do not reserve beyond available stock | Inventory | At reservation commit | Lock/version/atomic conditional update |
| One `reservationId` cannot apply twice | Inventory | At commit | Unique key + idempotency |
| Finalized order total matches lines | Order | At order creation/finalization commit | Domain calculation + constraints |
| Order cannot make illegal state transitions | Order | On every state commit | State machine + version check |
| Payment attempt not double-charged for same operation | Payment + gateway contract | Upon attempt completion/reconciliation | Stable idempotency key, ledger constraints |
| Paid order must eventually ship or refund/reconcile | Cross-service process | Within allowed business deadline | Saga/process manager + reconciliation |

Never use Order's local transaction to enforce stock invariants owned by Inventory. Inventory itself must expose an atomic `ReserveStock` operation.

### 4.2. Three boundary-defining questions

**Question A — Who owns the data being mutated?** If an invariant updates two entities inside the same domain, consider one aggregate or one local transaction at the owner. If it touches two distinct owners, determine what commits locally vs. what belongs to workflow progression.

**Question B — What must be true simultaneously?** If updating balance and reservation separately leaves broken totals when one is missing, they must commit together or use an equivalent atomic persistence mechanism.

**Question C — What may exist temporarily?** An Order in `PENDING_STOCK` while Inventory has not yet processed the command can be a valid state. By contrast, negative `Inventory.available` right after commit is a bug if the domain forbids it.

### 4.3. Hard invariants vs. progression conditions

For example, "customers may not order above their credit limit" can be interpreted in multiple ways:

- An order cannot be **confirmed** if total committed obligations exceed the limit.
- A `Pending` order may be **created**, then rejected if credit cannot be reserved.
- Credit limits are owned by a Credit service requiring an atomic `ReserveCredit` command.
- Displayed estimated balances can lag, whereas commit-time checks must be authoritative.

An ambiguous requirement invites errors like using stale caches to enforce strict invariants. Before choosing sagas/events, write down **consistency requirements, enforcement timing, and acceptable temporary divergence costs**.

## 5. Designing aggregates and boundaries within one service

### 5.1. Inventory example

An Inventory model has:

- `StockBalance(sku, warehouse, available)`
- `Reservation(reservationId, orderId, sku, quantity, status)`
- `InventoryOutbox(eventId, type, payload)`

Rules for `ReserveStock`:

1. `Quantity > 0`.
2. Valid SKU/warehouse.
3. `ReservationId` not previously applied, or duplicate commands return an idempotent result.
4. `Available >= quantity` at the concurrency-controlled write point.
5. On success, decrement `available` and insert the reservation.
6. Write the `StockReserved` intent inside the same transaction if the workflow requires reliable publishing.

In one SQL transaction:

```mermaid
flowchart TD
    Request["ReserveStock command"] --> Begin["Begin local transaction"]
    Begin --> Load["Lock/version check stock"]
    Load --> Check{"available >= quantity?"}
    Check -- "No" --> Reject["Business rejection / rollback"]
    Check -- "Yes" --> Update["Update stock + insert reservation"]
    Update --> Outbox["Insert outbox event"]
    Outbox --> Commit["Commit"]
    Commit --> Ack["Return success / acknowledge message"]
```

A transaction should wrap only the local data operations needing atomicity. Publishing to the broker typically happens **after commit** via an outbox relay, since the broker is outside the database transaction.

### 5.2. Not every use case needs a large aggregate

If a use case updates a single independent setting, the local transaction can be tiny. If an operation writes 15 tables because an aggregate was modeled too broadly, contention and latency rise.

Design aggregates around **real invariants**, not foreign-key ER diagrams. One table can hold many aggregate instances; one aggregate can span multiple tables. Do not force every reference into one giant transaction.

### 5.3. Reference other aggregates by identifier

An Order aggregate can hold `customerId`, `productId`, `reservationId`, and `paymentAttemptId` as **references**—not JPA entities of other services loaded/cascaded inside Order transactions.

Never configure ORM cascades so saving an Order automatically issues `UPDATE`s on tables owned by Inventory or Payment. Cross-context references are managed via contracts, workflow states, and reconciliation.

## 6. Local ACID alone does not protect invariants under concurrent requests

A domain method checking conditions properly can still fail when two transactions execute concurrently.

### 6.1. Lost update / oversell

Suppose `SKU-42` has 5 units left:

1. Transaction T1 reads `available=5`, wants to reserve 4.
2. Transaction T2 also reads `available=5`, wants to reserve 3.
3. Both checks pass because initial reads look sufficient.
4. Without safe write synchronization, the database may save corrupted values or allow both reservations despite needing 7 units total.

**An `if (available >= quantity)` check alone cannot solve this.** Synchronization at the persistence source is required.

### 6.2. Atomic conditional update

A PostgreSQL approach:

```sql
UPDATE inventory.stock
SET available = available - :quantity
WHERE sku = :sku
  AND warehouse_id = :warehouseId
  AND available >= :quantity
RETURNING sku, available;
```

If 1 row updates, the transaction enforced `available >= quantity` at the write point. If 0 rows update, distinguish missing SKU from insufficient stock per API needs.

The reservation record and outbox must be written in the **same transaction** as this `UPDATE`. A unique constraint on `reservationId` is still required to avoid deducting again on duplicate commands.

### 6.3. Pessimistic locking

Another approach uses `SELECT ... FOR UPDATE` or JPA `PESSIMISTIC_WRITE` on the stock row, then checks and writes inside that transaction.

```sql
BEGIN;

SELECT sku, available
FROM inventory.stock
WHERE sku = :sku
FOR UPDATE;

-- Application checks available >= quantity.
-- If insufficient: ROLLBACK or end transaction cleanly.
-- If sufficient:
UPDATE inventory.stock
SET available = available - :quantity
WHERE sku = :sku;

INSERT INTO inventory.reservation(
  reservation_id, sku, quantity, status
) VALUES (:reservationId, :sku, :quantity, 'RESERVED');

INSERT INTO inventory.outbox(
  event_id, event_type, aggregate_id, payload
) VALUES (:eventId, 'StockReserved', :sku, :payload);

COMMIT;
```

This uses PostgreSQL-style SQL syntax. Real code must handle insufficient stock branches, duplicate keys, timeouts, and automatic rollbacks. Locks create contention; never hold row locks while making HTTP calls or waiting on brokers.

### 6.4. Optimistic locking

Add a version to the aggregate:

```sql
UPDATE inventory.stock
SET available = :newAvailable,
    version = version + 1
WHERE sku = :sku
  AND version = :expectedVersion;
```

If affected rows = 0, another transaction mutated the record; reload/retry **within safe limits** or return a conflict. Versions prevent lost updates, though business logic must handle retries and uniqueness properly. Under heavy contention, frequent optimistic retries can cost more than row locks/conditional updates.

### 6.5. Unique constraints and idempotency

```sql
ALTER TABLE inventory.reservation
ADD CONSTRAINT uq_reservation_id
UNIQUE (reservation_id);
```

If the same `reservationId` arrives twice, the database blocks duplicate rows. However, operation order and rollback matter greatly: if the stock `UPDATE` succeeds yet the reservation `INSERT` fails a unique violation, **the entire transaction must roll back** so stock is not deducted a second time.

Running `SELECT existsById` before `INSERT` **does not replace** a unique constraint; two requests can both see nothing and both attempt `INSERT`. Also store a payload hash alongside the idempotency key if you must detect identical IDs carrying different quantities.

### 6.6. Do not interpret isolation levels mechanically

- `READ COMMITTED` prevents dirty reads yet still permits non-repeatable reads and other anomalies depending on SQL and DB.
- `REPEATABLE READ` maintains a steadier snapshot view per engine implementation, yet does not automatically make all invariants safe.
- `SERIALIZABLE` aims for results equivalent to a serial schedule, yet can abort transactions on serialization conflicts; applications must retry entire transactions per policy.
- Row locks and atomic conditions enforce specific local invariants without forcing the whole system onto `SERIALIZABLE`.

**Isolation levels must match access patterns and invariants**, not blindly pick "the highest." True safety also depends on the database engine, indexes, queries, unique constraints, and application error handling.

## 7. Java example: domain model and application transaction

### 7.1. Domain invariant

Plain Java example, independent of HTTP or JPA:

```java
public final class Stock {
    private final String sku;
    private int available;

    public Stock(String sku, int available) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU required");
        }
        if (available < 0) {
            throw new IllegalArgumentException("Negative available");
        }
        this.sku = sku;
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (available < quantity) {
            throw new InsufficientStockException(sku, quantity);
        }
        available -= quantity;
    }

    public int available() {
        return available;
    }
}
```

`Stock.reserve` expresses the business rule. To guard against concurrent updates, the persistence adapter must add optimistic locking, pessimistic locking, or atomic conditional updates.

### 7.2. Inbound port / use case

```java
public record ReserveStockCommand(
    String reservationId,
    String orderId,
    String sku,
    int quantity
) {}

public record ReserveStockResult(
    String reservationId,
    ReservationStatus status
) {}

public enum ReservationStatus {
    RESERVED, ALREADY_RESERVED, OUT_OF_STOCK
}

public interface ReserveStockUseCase {
    ReserveStockResult reserve(ReserveStockCommand command);
}
```

Commands enter the application layer, while controllers or message consumers in adapters translate incoming payloads. The domain stays unaware of HTTP statuses or Kafka headers.

### 7.3. Outbound ports

```java
public interface StockRepositoryPort {
    // Load row using the agreed concurrency policy.
    Stock loadForUpdate(String sku);
    void save(Stock stock);
}

public interface ReservationRepositoryPort {
    Optional<Reservation> findById(String reservationId);
    void insert(Reservation reservation);
}

public interface OutboxPort {
    void append(OutboxEvent event);
}
```

Ports reside in application/domain depending on module layout, implemented by PostgreSQL/JPA adapters. Avoid importing JPA entities or `EntityManager` inside the application layer if keeping the core persistence-agnostic.

### 7.4. Application service coordinating the local transaction

```java
@Service
public class ReserveStockService implements ReserveStockUseCase {
    private final StockRepositoryPort stockRepository;
    private final ReservationRepositoryPort reservationRepository;
    private final OutboxPort outbox;

    public ReserveStockService(
        StockRepositoryPort stockRepository,
        ReservationRepositoryPort reservationRepository,
        OutboxPort outbox
    ) {
        this.stockRepository = stockRepository;
        this.reservationRepository = reservationRepository;
        this.outbox = outbox;
    }

    @Override
    @Transactional
    public ReserveStockResult reserve(ReserveStockCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        Optional<Reservation> existing =
            reservationRepository.findById(command.reservationId());
        if (existing.isPresent()) {
            existing.get().assertSameRequest(
                command.orderId(), command.sku(), command.quantity());
            return new ReserveStockResult(
                command.reservationId(), ReservationStatus.ALREADY_RESERVED);
        }

        Stock stock = stockRepository.loadForUpdate(command.sku());
        try {
            stock.reserve(command.quantity());
        } catch (InsufficientStockException businessRejection) {
            return new ReserveStockResult(
                command.reservationId(), ReservationStatus.OUT_OF_STOCK);
        }

        stockRepository.save(stock);
        reservationRepository.insert(
            Reservation.reserved(command.reservationId(),
                command.orderId(), command.sku(), command.quantity()));

        outbox.append(OutboxEvent.stockReserved(
            command.reservationId(), command.orderId(),
            command.sku(), command.quantity()));

        return new ReserveStockResult(
            command.reservationId(), ReservationStatus.RESERVED);
    }
}
```

This illustrates **responsibilities**, not a complete production implementation. `Reservation`, `OutboxEvent`, and exception types must be defined explicitly. Add real persistence concurrency controls, a unique constraint on `reservationId`, and conflict handling. When returning `OUT_OF_STOCK` inside a transaction, note that accidental prior mutations would still commit; keep rejection paths side-effect-free or roll back deliberately.

**A race still exists** if two requests with the same `reservationId` both read no existing row. Database unique constraints and full transaction rollback serve as the final guardrail. Upon hitting a duplicate concurrent insert, roll back and re-read the committed outcome rather than swallowing an exception inside a rollback-only transaction.

### 7.5. Where should the transaction boundary sit?

With Spring, placing `@Transactional` on public application service methods is a pragmatic choice. To keep the application layer pure Java, use an external transactional decorator/adapter. Both involve trade-offs:

- Spring annotations are concise and readable, coupling application classes partially to the framework.
- Decorators preserve a framework-free core at the cost of extra configuration and wiring.

Either way, controllers and message consumers must invoke **the transaction-wrapped entry point**, never calling an internal method that bypasses the transaction proxy.

### 7.6. A transaction cannot span arbitrary resources

`@Transactional` governs only **the configured transaction manager and participating resources**. If `StockRepository` uses PostgreSQL A, `OutboxPort` uses database B, and the application calls HTTP Payment inside the same method, an annotation will not atomically commit across them.

When local transactions enforce invariants, verify:

- Do stock, reservation, and outbox truly share the same transaction manager?
- If multiple data sources exist, is transaction coordination explicitly designed?
- Does the ORM flush/cascade properly before commit?
- Do exceptions trigger rollback according to policy?
- When publishing events, is outbox used instead of uncommitted side effects?

## 8. Common transaction mistakes in Java/Spring applications

### 8.1. Self-invocation bypassing the proxy

Calling a `@Transactional` method from another method **on the same object** can bypass Spring's AOP proxy under typical configurations, failing to start the expected transaction.

Place boundaries on externalized public bean methods or use programmatic transactions/decorators where appropriate.

### 8.2. Checked exceptions and rollback rules

In common Spring configurations, transactions roll back by default on `RuntimeException` and `Error`, whereas checked exceptions may not trigger rollback unless configured. If a use case throws a checked exception after mutating tables, declare `rollbackFor` or avoid ambiguous designs.

Never assume every `throw` rolls back equally; write tests checking error paths after writes.

### 8.3. Scoping transactions only around individual `repository.save` calls

If an application calls `saveStock` and then `saveReservation` while each repository opens and commits its own transaction, a failure in the second leaves half-finished state.

Wrap the transaction around **the entire atomic write set**, not individual statements. Prevent adapters from committing independently when application consistency requires both.

### 8.4. Making HTTP calls while holding a transaction

Example:

```java
@Transactional
public void confirmOrder(String orderId) {
    Order order = repository.lock(orderId);
    paymentClient.authorize(order.paymentRequest()); // network call
    order.confirm();
    repository.save(order);
}
```

If Payment stalls for 10 seconds, the transaction holds connections and locks for seconds. If Payment authorizes yet the Order transaction rolls back, the external side effect remains.

**Solution:** split steps: persist `Pending`/intent → commit, call Payment with an idempotency key → persist outcome in a new transaction; or use a process manager/saga. Even for synchronous user flows, never assume local rollback undoes network side effects.

### 8.5. Overly broad transactions

Holding transactions across file processing, heavy computations, sending emails, calling external APIs, and awaiting events increases lock duration, connection pool pressure, and recovery difficulty.

Transactions should be **short, clear, and focused on atomic writes**. Move slow work outside the transaction unless semantics truly demand it and the tech supports it.

## 9. Transactional Outbox: bridging transactions and messaging

Once a local transaction finishes, a microservice may need to notify other services. A common bug is:

1. `INSERT` order and commit DB.
2. Publish `OrderPlaced` to broker.
3. Crash between steps.

Result: the Order exists, yet downstream never receives the event. Publishing before commit and then rolling back leaves downstream acting on an order that does not exist.

### 9.1. Outbox idea

Persist **business state and event-publishing intent** in the same database transaction:

```mermaid
sequenceDiagram
    participant App as Order Application
    participant DB as Order DB
    participant Relay as Outbox Relay
    participant Broker as Broker
    App->>DB: BEGIN
    App->>DB: Save Order(PENDING)
    App->>DB: Insert Outbox(OrderPlaced)
    App->>DB: COMMIT
    Relay->>DB: Read unpublished outbox
    Relay->>Broker: Publish OrderPlaced
    Broker-->>Relay: Publish acknowledgment
    Relay->>DB: Record publish progress
```

This ensures an Order mutation and its outbox record **exist together or fail together** at local commit. The relay may still publish duplicates if it crashes after broker ACK before marking published; consumers must be idempotent.

### 9.2. Outbox does not create distributed ACID

Do not mistake outbox for a transaction covering the broker and all consumers. It ensures **publishing intent** ties atomically to the source commit; downstream delivery and processing can still lag, duplicate, or reorder under certain conditions.

Each consumer must protect its own local invariants. Event-driven state transitions need:

- Stable `eventId` and `businessOperationId`.
- Consumer inbox/dedup or unique business keys.
- Consumer-side local transactions.
- State machine/version checks for out-of-order events.
- Retries, DLQs, and reconciliation for stuck messages.

## 10. Idempotency enables safe local transactions under retries

### 10.1. When responses are lost

Inventory commits reservation `R-123` and sends the response, which is lost on the network. Order cannot tell if Inventory succeeded, so it resends `ReserveStock` with **the same `reservationId`**.

If Inventory deducts stock again, invariants break or stock drops twice. If Inventory recognizes the duplicate request and returns the saved outcome, retries stay safe.

### 10.2. Business keys vs. message keys

Two distinct IDs serve different purposes:

- **`messageId`/`eventId`:** prevents reprocessing the exact same message upon broker redelivery.
- **`reservationId`/`paymentAttemptId`/`orderOperationId`:** prevents repeating business side effects for the same operation, even if upstream emits two messages with distinct `eventId`s.

Deduplicating `messageId` alone fails if producers issue a new message for the same business command. Business keys need explicit scope, payload validation, and retention lifecycles.

### 10.3. Processed-message table in consumers

```sql
CREATE TABLE inventory.processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
```

The consumer inserts the processed marker in the same transaction as domain updates. Duplicate deliveries hit the unique constraint and stop. Still, `processed_message` guards only **event-identity duplication**, not unique `reservationId`s, concurrency races, or business state rules.

### 10.4. Ack after durable processing

With at-least-once delivery, consumers must commit the local database transaction before ACKing/committing offsets. If a crash hits between DB commit and ACK, redelivery occurs and idempotency suppresses duplicate business effects.

ACKing before commit risks losing business work on crashes. No ACK timing creates true end-to-end exactly-once across an independent broker and database.

## 11. Cross-service invariants: what genuinely must be atomic?

Suppose a requirement states: "Never allow an Order to be `CONFIRMED` without reserved stock."

There are at least two interpretations:

1. **Hard condition at confirmation:** Order transitions to `CONFIRMED` only after receiving proof of `Inventory Reserved`. Before then, Order stays `PENDING_STOCK`.
2. **All steps commit instantaneously together:** creating Order, reserving stock, and authorizing payment must be atomic in one transaction across multiple services.

Interpretation 2 generally conflicts with microservice autonomy and real infrastructure. Interpretation 1 is achievable via **state machines + authoritative reservations + idempotent workflows**, though you still must handle cases where Inventory reserved stock while the event back to Order has not yet arrived.

### 11.1. Never use cached state to enforce an owner's hard invariant

If Inventory owns stock, Order must not read cached `available=5` and conclude a reservation of 5 succeeded. Caches grow stale; another request may have claimed stock meanwhile.

Order may use caches for **display estimates** or UX hints, while `ReserveStock` must validate and commit at Inventory.

### 11.2. Place invariants where data mutates

If an invariant spans stock balance and reservation, let Inventory decide. If an invariant spans order lines and finalized order discounts, clearly designate whether Order or Pricing holds authority. If two services always require committing together for an inseparable rule, **revisit service boundaries**.

Do not automatically add a saga to bridge flawed boundaries; sometimes merging two tightly coupled aggregates under one owner is simpler and safer.

## 12. Sagas and process managers for multi-service workflows

A **Saga** organizes a process into coordinated **local transactions** with compensation or recovery steps when individual steps fail. It does not create a system-wide ACID transaction.

Checkout example:

```mermaid
flowchart LR
    A["Order: Create Pending"] --> B["Inventory: Reserve"]
    B --> C["Payment: Authorize"]
    C --> D["Order: Confirm"]
    C -. "Authorization failure" .-> E["Inventory: Release"]
    E --> F["Order: Reject/Cancel"]
```

### 12.1. Explicit workflow states

An Order might progress through:

```mermaid
stateDiagram-v2
    [*] --> PENDING_STOCK
    PENDING_STOCK --> PENDING_PAYMENT: StockReserved
    PENDING_STOCK --> REJECTED: StockRejected
    PENDING_PAYMENT --> CONFIRMED: PaymentAuthorized
    PENDING_PAYMENT --> COMPENSATING: PaymentRejected
    COMPENSATING --> CANCELLED: StockReleased
    COMPENSATING --> MANUAL_REVIEW: CompensationFailed
```

This is an illustrative state diagram, not the only state machine. Real systems also model timeouts, duplicates, cancellations, partial fulfillment, fraud reviews, and `Unknown` states explicitly.

### 12.2. Choreography vs. orchestration

**Choreography:** services emit/consume events to advance workflows. Advantage: no central coordinator needed; drawback: end-to-end flows become hard to observe as many participants react and emit events.

**Orchestration:** a process manager/coordinator sends commands, tracks state, and picks next steps. Advantage: centralized workflow visibility; drawback: the coordinator must be durable and avoid turning into a God Service usurping domain invariants.

Either way, every owner still runs its own local transactions and retains domain authority.

### 12.3. Compensation is not rollback

`ReleaseStock` can compensate for `ReserveStock` prior to shipping. Yet refunding after capture incurs fees, delays, or regulatory rules; it **does not rewind history** like a SQL rollback.

Model compensations as explicit business actions rather than a generic undo function. Some side effects cannot be fully compensated; architecture must define terminal states or manual intervention policies.

### 12.4. Deadlines and reconciliation

A saga can stall when events go missing, workers crash, or downstream outages persist. Provide:

- Step-level and overall workflow timeouts.
- Durable state in the process manager.
- Idempotent commands and deduplicated responses.
- Bounded retries with backoff and DLQs.
- Reconciliation for overdue `Pending`/`Unknown` workflows.
- Dashboards highlighting pending, compensating, or manual-review workflows.

**Never treat an HTTP 202 response as workflow completion.** The system must drive flows forward or terminate in explainable business states.

## 13. "Unknown outcome" is a critical problem

Suppose a payment gateway authorizes successfully, yet the Payment service crashes before committing the result or returning a response.

The caller sees a timeout and cannot conclude authorization failed. Resending with a new key risks double-charging the customer.

Design approach:

1. Generate a stable `paymentAttemptId` and idempotency key.
2. Persist `PENDING`/intent in a local transaction before calling the gateway.
3. Reuse the same key across retries if supported by the provider.
4. On ambiguous timeouts, query the provider or reconcile by attempt.
5. Transition to `Paid`/`Declined` only with valid evidence.
6. Emit downstream events via outbox, never before local commit.
7. Maintain a Manual Review path if the provider yields no reliable answer.

**Rolling back a transaction in the Payment DB does not roll back a transaction at the payment gateway.** That is a side-effect boundary no annotation can cross.

## 14. Guarantee division across boundaries

| Scenario | Solved by local transaction? | What else is needed? |
| --- | --- | --- |
| Stock balance & reservation in same DB | Yes, if same transaction | Invariant + concurrency control + unique key |
| Order state & Order outbox in same DB | Yes | Relay + consumer idempotency |
| Order DB & Inventory DB updated together | Not automatically | Command/event workflow, saga, or boundary review |
| DB commits, HTTP response lost | Does not clear ambiguity | Idempotency key + status query/reconciliation |
| Message processed, broker ACK lost | Does not yield exactly-once | Inbox/dedup + post-commit ACK |
| Payment gateway succeeds, then app crashes | No | Provider idempotency + durable attempt + reconciliation |
| Querying another service's live data | Never query DB directly | Query API or owner command |
| Read model lags source of truth | Does not need cross-DB txn | Freshness policy, versions, replay |
| Consumer receives out-of-order events | Not solved locally | Aggregate version/state machine/ordering |
| Two requests write the same resource | Depends on isolation/SQL | Locks, versions, conditional updates, constraints |

## 15. Designing transaction boundaries in real microservices

### 15.1. Decision workflow

1. **List use cases:** `CreateOrder`, `ReserveStock`, `AuthorizePayment`, `ShipOrder`.
2. **List mutated data** per use case and the owner of each dataset.
3. **Write invariants** as testable conditions rather than vague phrases like "must stay consistent."
4. **Determine the atomic commit set:** changes that must succeed/fail together within one transactional resource.
5. **Design aggregates/APIs:** keep invariant enforcement inside the owner.
6. **Choose persistence concurrency policy:** unique constraints, locks, versions, atomic updates.
7. **Define cross-service processes:** `Pending` states, commands/events, compensations, timeouts.
8. **Design durability:** outbox, inbox/idempotency, ACKs, replay.
9. **Analyze failure modes:** pre-/post-commit crashes, unknown outcomes, network partitions.
10. **Test/monitor:** track invariant violations, stuck workflows, retries, and latencies.

### 15.2. Per-use-case transaction checklist

| Question | Required answer |
| --- | --- |
| Data owner? | Responsible service/aggregate |
| Atomic writes? | Tables/records inside the same local transaction |
| Specific invariant? | Formula or state rule that must never break |
| Isolation/concurrency? | Locks, versions, conditional updates, unique keys |
| Where does transaction start/end? | Application boundary, manager, and participating resource |
| Any network calls inside transaction? | Ideally none; if present, justified and strictly controlled |
| Reliable events needed? | Outbox committed alongside domain data |
| Can commands be retried? | Idempotency and duplicate policy |
| What if a crash occurs post-commit? | Read/retry/reconcile without duplicating effects |
| What if the next step fails? | `Pending`/compensation/manual review |
| Are privilege boundaries enforced? | Only owner writes authoritative data |

## 16. Case study: orders and inventory

### 16.1. Flawed design: a conceptual cross-service transaction

Order opens a transaction, inserts the order, calls Inventory over HTTP to update stock, calls Payment over HTTP, and then commits Order. If Payment times out:

- Inventory may have committed its reservation.
- Order rolls back, leaving no order record.
- Payment may or may not have authorized.
- HTTP timeout reveals nothing about remote commit state.

**No `ROLLBACK` inside Order can undo everything.** Even under synchronous orchestration, remote side effects live in separate transactions.

### 16.2. Owner-scoped design with local transactions

```mermaid
sequenceDiagram
    participant Client as Client
    participant Order as Order Service
    participant ODB as Order DB
    participant Inv as Inventory Service
    participant IDB as Inventory DB
    participant Pay as Payment Service
    participant PDB as Payment DB
    Client->>Order: PlaceOrder(requestId)
    Order->>ODB: Tx1: Order(PENDING) + outbox
    ODB-->>Order: Commit
    Order-->>Client: Order accepted / Pending
    Order->>Inv: ReserveStock(reservationId)
    Inv->>IDB: Tx2: stock + reservation + outbox
    IDB-->>Inv: Commit
    Inv-->>Order: StockReserved
    Order->>Pay: AuthorizePayment(attemptId)
    Pay->>PDB: Tx3a: record attempt
    PDB-->>Pay: Commit
    Pay->>Pay: Call gateway with stable key
    Pay->>PDB: Tx3b: result + outbox
    PDB-->>Pay: Commit
    Pay-->>Order: PaymentAuthorized
    Order->>ODB: Tx4: Confirm Order + outbox
    ODB-->>Order: Commit
```

This sequence diagram illustrates an illustrative **happy path**; implementations may use a message broker instead of HTTP, and real systems must add failure branches and reconciliation.

### 16.3. Step-by-step invariants

- **Tx1 Order:** do not create two Orders for the same client operation; order data and outbox commit together.
- **Tx2 Inventory:** do not over-reserve; one `reservationId` applies once; stock/reservation/outbox commit together.
- **Tx3 Payment:** payment attempts have stable identities, valid state transitions, and reconciled external outcomes.
- **Tx4 Order:** transition to `CONFIRMED` only with valid reservation + authorization evidence; transitions are idempotent and version-guarded.

### 16.4. Compensation scenario

If Inventory reserved stock yet Payment declined:

1. Order transitions to `COMPENSATING` or `REJECTED` per state machine.
2. Process manager sends `ReleaseReservation` using the same `reservationId`.
3. Inventory checks the reservation is still active, releases atomically, and records outbox.
4. Order records completion upon receiving `ReservationReleased`.
5. If release fails to complete, the workflow preserves a pending remediation state and retries/reconciles safely.

Never "compensate" by having Order directly `UPDATE inventory.stock`: the action must run through owner Inventory.

## 17. Difference between snapshots and strong invariants

In Order, copies like `productNameAtPurchase` or `unitPriceAtPurchase` can be owned by Order to preserve transaction history. Conversely, Order reading stock counts from a projection and treating that as a valid hold breaks down when invariants need current truth.

Classification:

- **Historical snapshot:** locked evidence of a transaction; does not change when Catalog changes.
- **Read projection:** derived/potentially lagging data suited for display or hints when allowed.
- **Authoritative command result:** state-changing decision whose invariants must be protected by the owner at commit.
- **Workflow state:** aggregated progress across owners, carrying `Pending`/`Unknown` states and needing reconciliation.

Separating these concepts trims synchronous dependencies while keeping mandatory rules intact.

## 18. Options when an invariant genuinely spans multiple services

Sometimes teams discover a rule needing simultaneous checks on data A and B. Three serious directions exist:

### 18.1. Consolidate decision authority under one owner

Create one service/aggregate owning the atomic decision. Others send commands or supply snapshots/contracts. This often fits when an invariant belongs inside one bounded context that was over-split.

### 18.2. Business-level reserve/commit protocols

Use operations carrying semantics like `HoldCredit`, `ReserveStock`, `ConfirmPayment`, `ReleaseReservation`. Each commits locally and returns a token/ID without holding DB locks across the whole workflow.

Advantages: recoverable and compensable. Trade-offs: extra intermediate states, timeouts, expiries, and reconciliation. Define what happens if tokens expire or users cancel mid-flow.

### 18.3. Deliberate distributed transaction management

Some platforms use 2PC/XA or data engines supporting cross-source transactions. This is a **conditional** technical option increasing coordinator coupling, availability sensitivity, resource locking, and driver/resource requirements. Never assume it works out of the box across HTTP microservices or external payment gateways.

For autonomous microservices, explicit stateful business workflows are generally preferred over long distributed locks. Yet if a domain truly demands cross-resource atomicity and the stack supports it, evaluate specific costs and failure semantics rather than banning it blindly by slogan.

## 19. Outbox, inbox, and uniqueness do not replace one another

| Mechanism | What it protects | What it leaves unsolved |
| --- | --- | --- |
| Domain invariant | Rules and transitions inside one owner | Races if DB does not enforce |
| Unique constraint | Prevents duplicate rows per business key | Other races or external side effects |
| Optimistic/pessimistic locks | Concurrency on written records | Duplicate commands on retry |
| Local transaction | Atomicity of a write set inside one resource | Commits on other resources |
| Transactional outbox | Publishing intent tied to local commit | Duplicate delivery, downstream effects |
| Consumer inbox/dedup | Reprocessing the exact same message | Two distinct message IDs for one business operation |
| Business idempotency | Duplicate side effects for the same operation | Unknown outcomes at unsupported providers |
| Saga/process manager | Progress and compensation across local txns | System-wide ACID rollback |
| Reconciliation | Detecting and healing stuck/drifted states | Eliminating transient inconsistency windows |

Reliable systems layer **multiple complementary safeguards** rather than expecting one tool to handle every failure mode.

## 20. Testing invariants and transaction boundaries

### 20.1. Domain unit tests

Verify domain model rules without a database:

```java
@Test
void cannotReserveMoreThanAvailable() {
    Stock stock = new Stock("SKU-1", 3);

    assertThrows(
        InsufficientStockException.class,
        () -> stock.reserve(4));

    assertEquals(3, stock.available());
}
```

This proves the method forbids invalid mutations **on a single object instance**. It does not prove the database avoids overselling under concurrent requests.

### 20.2. Integration tests for transaction atomicity

Use a database with production-like semantics, e.g., PostgreSQL via Testcontainers:

1. Seed `stock=5`.
2. Inside the transaction, update stock and insert reservation.
3. Inject a failure right before inserting outbox.
4. Assert rollback: stock remains 5, reservation does not exist, outbox has no event.
5. Repeat with a failure after inserting outbox but before commit.

Test real framework and persistence-adapter rollback behavior rather than assuming all exceptions roll back.

### 20.3. Concurrency tests

Send two parallel reserve requests for the same SKU whose combined quantity exceeds `available`, synchronized with a barrier/latch. Expected results:

- No set of reservations exceeds available stock.
- `available` never drops below zero.
- No lost updates in the database.
- Failing requests return clear business outcomes or retry safely.
- Unique reservation IDs hold under concurrency.

Never run sequential tests and declare the system race-safe.

### 20.4. Idempotency tests

Send the same `reservationId` 5 times with identical payloads:

- Only one business effect occurs.
- Duplicate messages return the prior result or a valid no-op.
- Reusing a `reservationId` with a different payload is flagged as a conflict rather than silently accepted.
- Duplicate outbox intents are never generated for one business action.

### 20.5. Crash-window tests

Simulate:

- Crash before DB commit.
- Crash after DB commit, before HTTP response.
- Crash after DB commit, before broker ACK.
- Outbox relay publishes successfully, then crashes before marking sent.
- Workflow reserved stock yet hasn't received Payment result.
- Compensation redelivered multiple times.
- Out-of-order or outdated events arriving.

Testing these exact fault windows matters more than running one happy-path integration suite where every service stays healthy.

## 21. Monitoring and operations

Metrics worth tracking:

| Metric | Interpretation |
| --- | --- |
| `transaction_commit`/`rollback` | Commit and rollback counts per use case |
| `deadlock`/`serialization_conflicts` | Concurrent write contention and isolation conflicts |
| `lock_wait_duration` | Lock waiting or row contention |
| `invariant_rejection_count` | Business rejections like `OUT_OF_STOCK` |
| `duplicate_command_count` | Idempotently handled duplicate commands |
| `outbox_backlog`/`oldest_age` | Unpublished intents awaiting broker |
| `consumer_retry`/`DLQ` | Downstream unable to progress normally |
| `pending_workflow_age` | Abnormally long-running processes |
| `compensation_failure_count` | Stuck compensation steps |
| `reconciliation_open_items` | Unresolved `Unknown` cases |
| `cross_service_db_access_denied` | Data boundaries catching invalid SQL paths |
| `payment_unknown_outcome` | External side effects needing verification |

Logs/traces should carry `correlationId`, `orderId`, `reservationId`, and `paymentAttemptId` as appropriate, avoiding unmasked sensitive financial data or PII in metric labels or logs. Keep an investigation runbook:

1. Which state is the workflow in?
2. Which local transactions committed?
3. Which events/outbox records were published/ACKed?
4. Did duplicates/timeouts/unknown outcomes occur?
5. Which owner has authority to execute recovery?
6. Do replay/compensation commands preserve original idempotency keys?

Do not resolve incidents by directly `UPDATE`-ing another service's tables outside approved tools and procedures, as doing so bypasses invariants and auditing.

## 22. Common anti-patterns

### "Having `@Transactional` makes the whole process safe"

Annotations protect only resources bound to the transaction manager. They do not roll back HTTP calls, already-consumed Kafka messages, or external payment captures.

### "If we check `available` before deducting, it can never go negative"

Two concurrent transactions can read the same `available`. Database constraints, locks, versions, or conditional updates are required for real concurrency.

### "Orders only need `Confirmed` or `Cancelled`; `Pending` isn't needed"

In multi-service processes, steps commit independently. Hiding intermediate states conceals uncertainty or returns misleading results.

### "Sagas can roll back anything"

Compensations are new business actions that can lag, fail, or be partially irreversible. Specify exact semantics and compensation conditions.

### "Every use case needs one really long transaction"

Longer transactions increase lock waits and connection pressure. Keep only writes needing atomicity inside; coordinate network side effects externally.

### "Using outbox gives exactly-once"

Outbox ties event intent to local commits; relays can still publish duplicates. Consumers still need idempotency and version/state checks.

### "One read-only query against another DB doesn't hurt boundaries"

Reading another owner's internal tables couples schemas, risks data leaks, and invites semantic misinterpretation; use query APIs or public projections.

### "Checking duplicates with `SELECT` is enough"

`SELECT` before `INSERT` has race conditions. Unique constraints, transactions, and conflict handling provide effective protection.

### "Eventual consistency means any state goes"

False: every local invariant must still hold. Eventual consistency applies to **synchronization across owners** under explicit deadlines, states, and recovery policies.

### "Just switch everything to `SERIALIZABLE`"

`SERIALIZABLE` increases aborts/retries and still does not span across separate databases/services. Nor does it replace ownership, idempotency, or external reconciliation.

### "The smaller the microservices, the more independent they are"

If two services must always commit together to preserve an uncompensable invariant, boundaries may be wrong. Revisit bounded contexts/aggregates instead of maintaining convoluted distributed transactions.

## 23. ADR template for transaction boundary decisions

```markdown
# ADR: Inventory reservation transaction boundary

## Context
Order creates orders and Inventory reserves stock.
Stock balance and reservation must stay atomically consistent.
Order and Inventory are separate data owners.

## Decision
- Inventory owns stock and reservations.
- ReserveStock is a public command with idempotent reservationId.
- Inventory uses one local transaction for:
  + atomic stock decrement / concurrency guard;
  + unique reservation record;
  + StockReserved/Rejected outbox intent (where applicable).
- Order does not UPDATE Inventory DB.
- Order stays PENDING_STOCK until proof arrives.
- Cross-service workflows enforce timeouts, retries, reconciliation.
- Payment is outside Inventory's transaction.

## Consequences
- Introduces intermediate states and requires outbox/consumer idempotency.
- Inventory schemas can evolve more independently.
- No system-wide SQL rollback; compensation has explicit semantics.

## Validation
- Parallel reservation tests; zero oversell.
- Rollback tests; stock/reservation/outbox atomicity.
- Duplicate reservationId tests.
- Crash-after-commit, before-response tests.
- Stuck workflow/reconciliation monitoring.
```

## 24. Practice exercises

### Exercise 1 — Finding the atomic commit set

Inventory contains `stock`, `reservation`, `outbox`, and `analytics_counter` tables in one database. When `ReserveStock` succeeds, the system deducts stock, inserts a reservation, publishes a notification, and increments analytics counts.

Determine:

- Which writes must share a transaction to protect invariants?
- Where does the outbox record sit?
- Should `analytics_counter` sit inside the critical transaction?
- If broker publishing fails post-commit, how is it handled?

**Hint:** `stock` + `reservation` + `outbox` form the critical write group if events must be reliable; analytics counts can update asynchronously from events/projections when the business allows, keeping critical transactions short.

### Exercise 2 — Two competing reserve commands

`Available=5`. Two parallel requests reserve 4 and 3. Both invoke `Stock.reserve` after reading `available=5`.

1. Why do domain unit tests pass while integration can still oversell?
2. Write an atomic conditional update or propose an optimistic version check.
3. How should a 0-row update result be handled?
4. If the reserve-4 request retries with the same `reservationId`, what stops deducting 4 again?

### Exercise 3 — Payment Unknown

Order created `Pending` and reserved stock. Payment calls the gateway and times out; unclear whether authorization succeeded.

1. Should a new authorize call with a different `attemptId` run immediately?
2. Which steps need local transactions inside Payment?
3. What idempotency key and reconciliation are required?
4. When may the reservation be released? When is Manual Review needed?

### Exercise 4 — Classifying invariants

Given these requirements:

- Stock available cannot be negative.
- Order captures the delivery address finalized at checkout.
- If Payment captured funds, Order must eventually confirm or process a refund.
- A product renamed in Catalog must immediately change in old Order History.
- One `reservationId` cannot deduct stock twice.

Classify each as hard invariant, snapshot semantics, eventual workflow obligation, or potentially flawed business requirement. For each, specify the owner and transaction boundary.

### Exercise 5 — Reviewing Spring code

```java
@Service
class CheckoutService {
    @Transactional
    void placeOrder(Order order) {
        orderRepository.save(order);
        inventoryHttpClient.reserve(order.id(), order.items());
        paymentHttpClient.charge(order.payment());
        outboxRepository.save(OrderPlaced.of(order));
    }
}
```

List the side effects not rolled back if Order DB rolls back, connection/lock holding risks, and how to refactor into local transactions plus a stateful workflow. Propose matching crash-window tests.

## 25. Implementation checklist

- [ ] Every dataset/aggregate has a clear owner.
- [ ] Invariants are written as testable conditions specifying when they must hold.
- [ ] Two services never concurrently write to the same authoritative table.
- [ ] Writes needing atomicity sit within one local transactional resource.
- [ ] Transaction boundaries sit at appropriate use-case/application entry points, not scattered per `save`.
- [ ] Domain models guard state transitions and business validation.
- [ ] Databases enforce needed unique constraints, locks, versions, or conditional updates.
- [ ] Concurrency tests verify zero oversell, lost updates, or double-spend.
- [ ] Runtime transaction managers cover all participating repositories and outbox writes.
- [ ] DB transactions are never held open awaiting HTTP/broker/external gateways absent special design.
- [ ] Outbox is used when local changes require reliable event emission.
- [ ] Consumers enforce idempotency, inbox/dedup, and post-commit ACKs.
- [ ] Business operation IDs persist across retries, not just `messageId`.
- [ ] `Pending`/`Unknown`/`Compensating` states exist where workflows can sit incomplete.
- [ ] Cross-service sagas/managers include timeouts, retries, compensations, and reconciliation.
- [ ] Off-DB side effects carry idempotency keys or outcome verification mechanisms.
- [ ] Event contracts/versions and state machines tolerate duplicates and out-of-order delivery.
- [ ] Isolation levels and rollback policies are tested against a real database.
- [ ] Projection read paths are never mistaken for authoritative decision sources.
- [ ] Negative tests ensure services cannot modify tables owned by others.
- [ ] Logs/metrics/traces surface rollbacks, outbox lag, and stuck workflows.
- [ ] Runbooks cover replay/compensation and governed operational interventions.
- [ ] When invariants cannot be separated, service boundaries are re-evaluated.

## 26. Conclusion

**Transaction boundaries and data ownership boundaries must tell the same story.** A service is responsible for protecting invariants over the data it owns; a local transaction is the tool for committing changes that must succeed or fail together. Domain rules must be backed by database concurrency controls so they remain valid under concurrent requests.

When business processes span multiple microservices, never stretch a local transaction across the network expecting system-wide rollback. Instead, define valid intermediate states, command/event contracts, idempotency, transactional outbox, sagas or process managers, compensations, and reconciliation. For invariants that cannot be split or compensated, revisit bounded context/service boundaries.

**Reliable design does not guarantee every service changes at the exact same instant; it guarantees each local commit preserves the owner's rules, while cross-service workflows advance, detect failures, and recover transparently.**
