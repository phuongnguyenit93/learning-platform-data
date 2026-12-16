# Assessing Changes to Concurrency, Atomicity, and Synchronization

An order-placement feature checks whether inventory has enough stock, subtracts the quantity, creates an order, and sends a notification. With a single request, the flow appears correct. Yet if two customers buy the last item simultaneously, both requests may read quantity as 1 and both confirm an order. A small change—extracting a method, moving to a repository, or adding an external service call—can widen the gap between checking and writing data, causing bugs to appear only under concurrent load.

This is a risk involving **concurrency, atomicity, and synchronization**. These concepts are related but not synonymous: concurrency means multiple operations make overlapping progress; atomicity determines whether a group of changes is observed as a single unit; synchronization coordinates order or access to protect invariants. A database transaction does not automatically protect side effects at a payment provider, and an in-process mutex does not protect data across multiple application instances.

This lesson belongs to the **Risks and Trade-offs** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps recognize Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect responsibility and maintainability risks; learners verify with context, tests, and metrics before selecting an appropriate refactoring technique. This lesson focuses on **evaluating invariants and synchronization boundaries before changing structure or execution flow**, so you do not inadvertently introduce race conditions, lost updates, half-finished states, or deadlocks.

## 1. Learning Objectives

After this lesson, you can:

1. Identify invariants that must hold when multiple requests or workers mutate data concurrently.
2. Distinguish concurrency, atomicity, isolation, and synchronization.
3. Recognize lost updates, check-then-act races, write skew, duplicate execution, and event ordering bugs.
4. Choose transaction boundaries matching invariants and updated data.
5. Compare atomic SQL updates, optimistic concurrency control, and pessimistic locking.
6. Understand the limits of in-process mutexes, database transactions, and distributed locks.
7. Evaluate retries, idempotency, outbox, and compensation in multi-system workflows.
8. Design controlled race tests instead of relying on sleeps or scheduler luck.
9. Read metrics/logs to spot contention, deadlocks, retry storms, and consistency issues.
10. Weigh trade-offs in correctness, throughput, latency, operational complexity, and maintainability before refactoring.

## 2. Four Concepts to Distinguish

| Concept | Question | Example |
| --- | --- | --- |
| **Concurrency** | Can multiple operations make overlapping progress? | Two requests buying the same SKU |
| **Atomicity** | Are a group of changes committed or rolled back as one unit? | Deducting stock and creating a reservation in one transaction |
| **Isolation** | To what extent does one concurrent operation see another's changes? | Two transactions reading quantity before updating |
| **Synchronization** | What mechanism coordinates access or order? | Row lock, version check, keyed queue |

### 2.1. Atomicity Does Not Equal Concurrency Safety

A transaction can be atomic yet still let two transactions read the same stale value and overwrite each other if isolation/locking is insufficient to protect the invariant. Conversely, a single SQL statement can safely update one row conditionally without guaranteeing multiple tables update together.

### 2.2. Synchronization Does Not Automatically Create Atomicity

A mutex can force two code blocks in the same process to run sequentially, yet if the first operation writes to the database and the process crashes before writing the second table, data stays half-updated. For atomicity across multiple database changes, an appropriate transaction is needed.

### 2.3. Transactions Do Not Span Every System

A PostgreSQL transaction cannot automatically roll back an amount authorized at a payment provider or an email already sent. Workflows spanning multiple systems require idempotency, outbox, compensation, or sagas depending on business rules.

## 3. Start from Invariants, Not from Locks

An invariant is a condition that must always remain true for business state. Before choosing a transaction or lock, write down the exact condition to uphold.

Inventory examples:

- available quantity is non-negative.
- A reservation never holds more than remaining allocatable stock.
- An order is confirmed only when its reservation is valid.
- A retried request must not deduct inventory twice.

Payment examples:

- Total refunded amount never exceeds total captured amount.
- A payment authorization is never captured twice due to retries.
- An order never emits a confirmed status before payment conditions are met.

Usage-limit examples:

- Voucher redemptions never exceed quota.
- An idempotency key binds to only one corresponding business payload.
- A terminal state never transitions back to an earlier state unless the domain allows it.

### 3.1. Write Testable Invariants

A statement like "inventory must be consistent" is too vague. Write specifically:

1. For every SKU, available >= 0.
2. Total quantity of active reservations does not exceed allocatable stock.
3. When reservation succeeds, quantity is reserved before the order is confirmed.
4. When reservation fails, no confirmed order exists.

Concrete invariants guide whether you need an atomic update, constraint, transaction, lock, or compensating workflow.

### 3.2. Identify the Owner of the Invariant

If Inventory owns available quantity, Order should not read the stock table and update it directly. Order sends a reserve request across a contract; Inventory checks and enforces its invariant. Ownership boundaries are also synchronization decision boundaries.

## 4. Running Scenario: Two Customers Buying the Last Item

Suppose SKU-RED has available = 1. Two requests A and B run nearly simultaneously:

1. A reads available = 1.
2. B reads available = 1.
3. A concludes stock is available.
4. B concludes stock is available.
5. A subtracts 1 and creates an order.
6. B subtracts 1 and creates an order.

If each step executes as a separate query without protection, both orders can be confirmed even though only one item exists in stock.

### 4.1. Illustrating the Race Condition

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Inventory DB
    A->>DB: Read available = 1
    B->>DB: Read available = 1
    A->>A: Check available > 0
    B->>B: Check available > 0
    A->>DB: Decrement quantity
    B->>DB: Decrement quantity
    Note over A,B: Both decided based on the same stale snapshot
~~~

The bug is not in subtraction itself. The bug is that checking the condition and changing state are not protected as a single business-meaningful operation.

## 5. Lost Update: Newer Write Overwrites Older Write

Another example is two requests updating a balance or profile concurrently:

- Initial balance = 100.
- Request A reads 100 and wants to add 20.
- Request B reads 100 and wants to subtract 10.
- A writes 120.
- B writes 90.

The final result 90 loses A's update. If business rules require both changes, the right value is 110.

### 5.1. How Read-Modify-Write Causes Lost Updates

~~~ts
async function addBalance(
  accountId: string,
  delta: number,
  repository: AccountRepository
): Promise<void> {
  const account = await repository.find(accountId);
  if (!account) throw new Error("ACCOUNT_NOT_FOUND");

  account.balanceCents += delta;
  await repository.save(account);
}
~~~

If find and save are two separate operations without a version check or lock, two requests can overwrite each other.

### 5.2. Choose Atomic Updates When Business Rules Permit

~~~sql
UPDATE account
SET balance_cents = balance_cents + :delta
WHERE account_id = :account_id;
~~~

A direct database increment avoids reading an old value into the application and writing back an absolute value. However, if limits, currency checks, or ledger entries must accompany the same transaction, expand the design accordingly.

### 5.3. Not Every Addition Is Business-Valid

For non-negative accounts, the condition must be part of the update statement itself:

~~~sql
UPDATE account
SET balance_cents = balance_cents - :amount
WHERE account_id = :account_id
  AND :amount > 0
  AND balance_cents >= :amount
RETURNING balance_cents;
~~~

The condition amount > 0 protects the example against a negative input turning subtraction into addition. In real systems, validate amount and currency at the boundary and add suitable constraints if the invariant belongs to the database. If zero rows return, either the account does not exist, balance is insufficient, or amount is invalid; callers must distinguish cases per contract if business rules require. Never read balance first and subtract later with two unprotected statements.

## 6. Check-Then-Act: Checking Before Acting

Check-then-act occurs when code checks a condition and then acts on the result while state can change between the two steps.

Example:

~~~ts
if (await inventory.hasAvailable(sku, quantity)) {
  await inventory.decrease(sku, quantity);
}
~~~

Between hasAvailable and decrease, another request can take the stock. Splitting methods does not make the operation atomic; in fact, adding a network call can widen the race window.

### 6.1. Put the Condition Inside the Mutating Statement

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

The database evaluates the condition and updates the row in the same statement. If no row returns, no reservation succeeded. For a single SKU and row, this is often simpler than building application-level locks.

### 6.2. Use Constraints as a Final Guardrail

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_available_nonnegative
CHECK (available >= 0);
~~~

A constraint prevents negative state from committing even if another write path bypasses application validation. Constraints do not replace reservation logic, but they provide an important invariant safeguard.

## 7. Atomicity: Deciding Which Changes Must Commit Together

A business operation may modify multiple records:

- Deduct inventory available.
- Create a reservation.
- Create order line or order record.
- Write audit/outbox record.

If these changes live in the same database and must succeed or fail together, a transaction can guarantee atomicity.

### 7.1. Illustrative Transaction

~~~sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;

-- Application must inspect affected row count.
-- If not exactly one row updated, roll back.

INSERT INTO reservation (
  reservation_id,
  order_id,
  sku,
  quantity,
  status
) VALUES (
  :reservation_id,
  :order_id,
  :sku,
  :quantity,
  'active'
);

INSERT INTO orders (
  order_id,
  status
) VALUES (
  :order_id,
  'pending'
);

COMMIT;
~~~

This SQL sketches the transaction; real code must check the UPDATE row count and roll back if stock is insufficient. If an insert fails, the transaction rolls back earlier changes in the same transaction.

### 7.2. Atomicity Does Not Automatically Guarantee Business Ordering

A transaction can commit all changes together yet still not ensure an external step completed earlier. If the workflow calls a payment provider before the transaction, the authorization may exist even if the transaction fails. Compensation or workflow state is needed to handle that.

### 7.3. Do Not Hold Transactions Open Across Long Network Calls

Calling a payment provider or sending an email while holding row locks prolongs lock duration, increasing contention and deadlocks. Usually better:

1. Validate data and create an idempotent intent/command.
2. Execute external operations outside the transaction in a recoverable workflow.
3. Commit the appropriate state.
4. Use outbox/workers to deliver events after commit.

Exact ordering depends on domain rules and compensation capabilities; no single sequence fits every system.

## 8. Isolation Levels and Common Anomalies

Isolation governs how concurrent transactions see each other's changes. Exact names and guarantees depend on the database; consult the documentation of the DBMS in use.

| Anomaly | Short Description | Example |
| --- | --- | --- |
| Dirty read | Reading uncommitted data | Transaction B sees A's temporary balance |
| Non-repeatable read | Reading the same row twice yields different values | Product price changes between two queries |
| Phantom read | Same predicate query returns a changing row set | Active reservation count changes |
| Lost update | Overwriting another transaction's update | Two requests edit the same balance |
| Write skew | Transactions update different rows yet jointly break an invariant | Two doctors both turn off the last on-call shift |

Not every database allows every anomaly at every isolation level. For example, many engines use MVCC with specific behaviors. Never infer guarantees from isolation level names alone; verify the actual database, driver, and transaction mode.

### 8.1. Write Skew: Each Transaction Modifies a Different Row

Suppose at least one doctor must always be on call. Both doctors A and B are currently on call. Two concurrent transactions:

1. A sees B is still on call, so A can go off call.
2. B sees A is still on call, so B can go off call.
3. A updates A's row to off.
4. B updates B's row to off.

Because the two transactions modify different rows, locking only the updated row may not protect the overall invariant. A predicate-protecting lock/constraint/serializable strategy for the group invariant is needed.

### 8.2. Serializable Has Costs

Serializable can detect or prevent schedules not equivalent to a serial order, yet it may abort transactions so callers must retry. It does not mean "concurrency errors never happen". Code must handle serialization failures and retry safely.

## 9. Optimistic Concurrency Control

Optimistic locking fits when conflicts are infrequent and stale-version updates can be detected.

### 9.1. Version Column

~~~sql
UPDATE orders
SET status = :new_status,
    version = version + 1
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If zero rows are updated, another request changed the version or the order does not exist. The caller must re-read and decide whether the command still applies to the new state or return a conflict.

### 9.2. TypeScript Contract

~~~ts
type OrderSnapshot = Readonly<{
  id: string;
  status: "pending" | "confirmed" | "cancelled";
  version: number;
}>;

interface OrderRepository {
  find(id: string): Promise<OrderSnapshot | null>;
  updateStatus(
    id: string,
    expectedVersion: number,
    status: OrderSnapshot["status"]
  ): Promise<"updated" | "conflict" | "not_found">;
}
~~~

### 9.3. When Optimistic Locking Fits

- Conflicts are rare.
- Conflicts can be surfaced so users or callers decide.
- Operations can safely re-read and retry.
- Transactions are short.

### 9.4. Trade-offs

- Requests may need to retry on conflict.
- Callers must handle stale data.
- Under frequent conflicts, retries can increase load and latency.
- Versions must be incremented consistently across every write path.

## 10. Pessimistic Locking

Pessimistic locking locks resources before mutating so other transactions wait or fail depending on the database.

~~~sql
BEGIN;

SELECT available
FROM inventory
WHERE sku = :sku
FOR UPDATE;

-- Check available and update within the same transaction.
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;

COMMIT;
~~~

Row locks prevent two transactions from executing the critical section on the same row concurrently in an uncoordinated way. Still, check row counts, handle missing rows, and keep transactions short.

### 10.1. When Pessimistic Locking Fits

- Conflicts are frequent.
- Critical sections are short and well-defined.
- Operations on a resource must be serialized.
- Waiting for locks is preferable to conflict retries.

### 10.2. Costs

- Long request waits under high contention.
- Long-held locks reduce throughput.
- Deadlock risk if transactions lock resources in different orders.
- Lock timeouts must be handled explicitly.
- One stalled transaction can queue up many requests.

## 11. Choosing Atomic Statement, Optimistic, or Pessimistic?

| Scenario | Potentially Suitable Initial Choice | What to Verify |
| --- | --- | --- |
| Deduct stock for one SKU if sufficient | Atomic conditional UPDATE | Row count, constraints, related transactions |
| Update a low-contention order | Optimistic version check | Conflict response and retries |
| Many requests contending for one hot quota | Atomic counter or appropriate lock | Hot rows, throughput, fairness |
| Reading multiple rows to enforce a shared invariant | Transaction with suitable isolation/locking | Predicate protection, write skew |
| Workflow calling external providers | Workflow + idempotency/compensation | Timeout ambiguity and recovery |
| Multiple workers processing same message | Claim/lease + idempotency | Duplicate delivery, lease expiry |

Never choose a lock just because it feels "safer". Choose the simplest mechanism that provably preserves the invariant under expected concurrency.

## 12. Deadlocks and Lock Ordering

Deadlocks occur when transactions wait on each other in a cycle:

- Transaction A locks row 1, waits for row 2.
- Transaction B locks row 2, waits for row 1.

Databases can detect and abort one transaction. Applications must handle deadlock errors with bounded retries if the transaction can safely rerun.

### 12.1. Lock Ordering Rule

When transactions must lock multiple resources, acquire locks in a consistent order—for example, sorting SKUs or account IDs before locking. This lowers wait-cycle likelihood without eliminating every deadlock.

### 12.2. Keep Critical Sections Short

Do not make HTTP calls, send emails, or wait for users while holding database locks. Read/write what is required, commit early, and process external tasks outside the transaction via workflows.

### 12.3. Bounded Deadlock Retries

Retries must:

- Retry only error classes identified as transient.
- Enforce a maximum attempt count and backoff.
- Use idempotency or safe transaction boundaries.
- Emit metrics for retry counts and final failures.
- Avoid synchronized retry bursts when the database is already overloaded.

## 13. Idempotency and Duplicate Execution

Concurrency is not only two requests updating the same row. A request can be resent after timeout, a worker can receive the same message multiple times, or a client can double-click a button.

### 13.1. Idempotency Keys

Commands creating a reservation or authorizing payment should carry a stable key representing the business intent. The database can store the key with a unique constraint and its outcome.

~~~sql
CREATE TABLE idempotency_record (
  idempotency_key TEXT PRIMARY KEY,
  request_hash TEXT NOT NULL,
  response_json JSONB,
  status TEXT NOT NULL
);
~~~

On repeated requests:

- Same key and same payload: return stored response or in-progress status.
- Same key but different payload: reject per contract.
- Key does not exist: create record and process inside an appropriate transaction.

### 13.2. Idempotency Is Not Free

Define key retention period, payload hashing, access control, pending states, and crash recovery. If keys expire too early, a late retry can repeat side effects.

### 13.3. Idempotent Consumers

Event consumers can insert eventId into an inbox table with a unique constraint in the same transaction as internal side effects. On duplicate receipt, it detects the event was already processed. External side effects still require idempotency at their boundaries.

## 14. Event Ordering and Asynchronous Synchronization

Message brokers typically guarantee ordering only within a specific scope, such as a partition or key, not globally. If OrderConfirmed and OrderCancelled arrive out of order, a consumer may display stale state.

### 14.1. Use Aggregate Versions or Sequences

Events can carry:

~~~ts
type OrderEvent = Readonly<{
  eventId: string;
  orderId: string;
  aggregateVersion: number;
  type: "OrderConfirmed" | "OrderCancelled";
  occurredAt: string;
}>;
~~~

Consumers check versions and apply according to contract. Late-arriving events with a lower version than already-processed state can be ignored or routed to reconciliation. Timestamps alone are unreliable because clocks can drift.

### 14.2. Outbox Protects State Writes and Event Recording

Writing domain state and outbox records in the same database transaction prevents "committed state but forgot to record event". Publishers deliver events after commit and may deliver duplicates; consumers must be idempotent.

### 14.3. Choosing Synchronous vs. Asynchronous

- Synchronous fits when callers need immediate results and transactions/latency permit.
- Asynchronous fits when eventual consistency is acceptable and processing time must be decoupled.
- Never use events merely to avoid a method call; events add retries, ordering, observability, and operational overhead.

## 15. In-Process Mutexes vs. Distributed Coordination

An in-memory mutex only coordinates tasks sharing the same mutex instance inside one process. If the app runs across multiple containers/VMs, each instance has its own mutex.

### 15.1. When Local Mutexes Fit

- State is shared within a single process.
- Resources do not require coordination across instances.
- Lock hold duration is short.
- Process and state lifecycles are controlled.

### 15.2. Local Mutexes Do Not Protect Multi-Instance Databases

If two pods write to the same inventory table, per-pod mutexes do not stop pod A and pod B from running concurrently. Enforcement must live where state lives: atomic database updates, row locks, unique constraints, or distributed coordination with clear semantics.

### 15.3. Distributed Locks Have Their Own Trade-offs

Distributed locks face lease expiry, network partitions, clock assumptions, and stale clients continuing to write after lease expiration. For critical resources, fencing tokens or version checks may be needed to reject stale writers. Never treat a distributed lock as a magic primitive without checking failure modes.

## 16. Async Code and Race Conditions Within One Process

JavaScript executes synchronous segments until yielding, yet multiple async tasks interleave at `await` points. Thus check-then-act across `await`s can still race.

~~~ts
let available = 1;

async function reserveOne(): Promise<boolean> {
  const observed = available;
  await Promise.resolve();
  if (observed < 1) return false;
  available = observed - 1;
  return true;
}

const results = await Promise.all([reserveOne(), reserveOne()]);
// Both can return true even though final available is 0.
~~~

Two calls can read observed = 1 before either writes back available. Both return true despite only one unit existing.

### 16.1. Solutions Depend on Ownership

- If state belongs solely to one process, use a local queue/mutex or make the critical section synchronous.
- If state lives in a database or is shared across instances, use database atomic updates/transactions.
- If the workflow spans multiple services, use reservations/leases/idempotency and compensation.

Never choose a local mutex when canonical state resides in a database accessed by multiple instances.

## 17. Refactoring Can Alter Concurrency Windows

A structural change can accidentally shift when reads/writes happen or how long locks are held:

- Splitting one transaction into two repository calls.
- Moving a network call inside a transaction.
- Extracting a method while pulling a query before the lock.
- Replacing an atomic UPDATE with application read-modify-write.
- Adding an async event while dropping its ordering key.
- Replacing one idempotent command with multiple unkeyed side effects.

### 17.1. Before and After Must Preserve the Same Invariants

When refactoring:

1. Diagram current read/write order.
2. Identify critical sections and transaction boundaries.
3. Document side effects before/after each failure point.
4. Write concurrency tests for invariants.
5. Change one boundary at a time.
6. Compare behavior under concurrency before and after.

### 17.2. Splitting Methods Does Not Make Operations Atomic

Extract Method improves readability but does not create transactions or locks. If the new method is called elsewhere, ensure all callers pass through the same invariant-protecting mechanism.

### 17.3. Moving Responsibilities Must Accompany Synchronization Authority

Move Method to the module owning the data can clarify invariants, yet you must check transactions and callers. If the new module cannot atomically update related data, a command/transaction contract or compensating workflow may be needed.

## 18. Controlled Concurrency Testing

Concurrency tests should not rely on sleeps or hope the scheduler triggers the right race. Create a synchronization point so both workers arrive together before proceeding.

### 18.1. Simple Barrier for Async Tests

~~~ts
class Barrier {
  private waiting = 0;
  private release!: () => void;
  private readonly gate = new Promise<void>(resolve => {
    this.release = resolve;
  });

  constructor(private readonly parties: number) {}

  async wait(): Promise<void> {
    this.waiting += 1;
    if (this.waiting === this.parties) this.release();
    await this.gate;
  }
}
~~~

Tests can have two operations both read the snapshot, await the barrier, and then write together. With real database tests, use test-layer hooks/barriers to synchronize two connections at a defined point.

### 18.2. What to Assert?

- Total reservations never exceed stock.
- Only one request succeeds when only one item remains.
- Available never becomes negative.
- Conflicts return the exact contract response.
- Retries do not create duplicate reservations/payments.
- A rolled-back transaction leaves no outbox record.

### 18.3. Integration Tests Need a Real Database

Fake repositories do not faithfully simulate locks, isolation, unique constraints, or serialization failures. Use a production-compatible test database to verify query and transaction behavior. Keep tests deterministic using barriers, timeouts, and cleanup.

### 18.4. Do Not Use Sleep to Prove Races

A 100 ms sleep behaves differently on CI, developer laptops, and under load. Use latches, barriers, controlled promises, or database lock hooks to coordinate ordering. Timeouts exist only to keep tests from hanging, not as race-triggering mechanisms.

## 19. Testing Optimistic Conflicts and Retries

A fake repository can simulate version conflicts to verify callers:

~~~ts
async function confirmWithRetry(
  repository: OrderRepository,
  orderId: string,
  maxAttempts: number
): Promise<void> {
  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    const order = await repository.find(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");
    if (order.status !== "pending") {
      throw new Error("ORDER_NOT_PENDING");
    }

    const result = await repository.updateStatus(
      orderId,
      order.version,
      "confirmed"
    );
    if (result === "updated") return;
    if (result === "not_found") throw new Error("ORDER_NOT_FOUND");
  }

  throw new Error("ORDER_CONCURRENCY_CONFLICT");
}
~~~

Retry loops must be bounded. In practice, callers need backoff/jitter under high contention, must distinguish conflicts from other errors, and must ensure external side effects do not execute before the version update succeeds.

## 20. Observing the System Under Increasing Concurrency

| Metric/Evidence | What It May Indicate | What to Inspect Further |
| --- | --- | --- |
| Lock wait duration | Row/table contention | Queries holding locks, transaction duration |
| Deadlock count | Lock ordering or transaction overlap | Deadlock graphs and resource order |
| Optimistic conflict rate | Multiple writers updating same version | Whether to retry, serialize, or partition data |
| Serialization failure rate | Isolation strategy aborting transactions | Retry safety and transaction size |
| Inventory invariant violation | Race or write path bypassing owner | Atomic updates, constraints, data repair |
| Duplicate idempotency key/payload mismatch | Inconsistent retry/client behavior | Request hashes, retention, and callers |
| Outbox lag | Slow publisher/consumer | Broker availability, batch size, retries |
| Duplicate/out-of-order events | Delivery semantics and consumer handling | eventId, aggregateVersion, partition key |
| Transaction duration | Long critical section | Network calls/CPU work inside transactions |
| Retry rate and depth | Conflicts/transient faults or retry storm | Backoff, caps, idempotency |

No single lock wait or conflict rate threshold fits every system. Compare against baselines, latency objectives, real load, and business impact.

## 21. Trade-offs When Selecting Synchronization Mechanisms

| Mechanism | Advantages | Costs/Risks | Suitable When |
| --- | --- | --- | --- |
| Atomic conditional update | Fewer round trips, enforces condition on single row | Multi-step logic harder to express | Single compact invariant in DB |
| Database transaction | Atomicity across multiple DB changes | Locks, contention, transaction failures | Changes must commit together |
| Optimistic version | No long locks when conflicts are rare | Conflicts/retries and stale state | Low contention, caller handles conflicts |
| Pessimistic row lock | Serializes critical section | Waits, deadlocks, lower throughput | High contention, short critical section |
| Keyed queue | Serializes processing per aggregate/key | Per-key throughput, lag, broker ops | Async workloads tolerant of queueing |
| Local mutex | Simple within a single process | Does not protect multi-instance or external DB | Process-local state with clear lifecycle |
| Distributed lock | Coordinates across instances | Lease/partition/fencing complexity | Clear need with designed failure semantics |
| Saga/compensation | Coordinates multi-system workflows | Intermediate states, complex recovery | No shared distributed transaction |

### 21.1. Optimizing Throughput Can Increase Complexity

Sharding counters or splitting inventory into buckets can ease hot rows at the cost of complex aggregation and invariant enforcement. Apply only when metrics confirm a real bottleneck and exact semantics can be defined.

### 21.2. Strong Consistency Has Costs

Waiting for all consumers to update before responding increases latency and lowers availability. If business rules allow eventual consistency, event-driven projections can work well. Yet temporary states, stale-read possibilities, and reconciliation must be specified clearly.

### 21.3. Never Optimize Locks Before Understanding Invariants

Shortening lock duration by moving checks outside transactions can create races. Optimizations must preserve invariants and be measured under representative workloads.

## 22. Connection to Code Smells and Responsibilities

| Code Smell | Concurrency Risk Potentially Hidden | Question to Check |
| --- | --- | --- |
| **Long Method** | Interleaved reads/writes/side effects obscure critical sections | Which steps must be atomic? |
| **Large Class** | Multiple write paths to same state, mixed sync policies | Who owns invariants and locks? |
| **Duplicate Code** | Callers use different transaction/locking logic for same rule | Are multiple copies guarding the same invariant? |
| **Feature Envy** | Module reads state and checks locally before writing | Can the owner provide an atomic command? |
| **Shotgun Surgery** | Lock/version change requires updating many callers | Is there a centralized sync contract? |
| **Data Class** | Callers mutate collections/state bypassing invariants | Encapsulate state or provide atomic commands? |
| **Inappropriate Intimacy** | Consumers rely on internal transaction/state details | Do module boundaries protect ownership? |

A long method does not automatically cause races. A large class does not automatically need locks. Smells simply prompt questions about where invariants live, who owns state, and how operations coordinate.

## 23. Process for Assessing a Change with Concurrency Risk

1. **Identify canonical state:** which data is the source of truth and which module owns it?
2. **Write invariants:** what conditions must always hold across concurrent requests/workers?
3. **Trace read/write operations:** map exact sequence of queries, awaits, commits, and side effects.
4. **Mark critical sections:** which parts must be protected together?
5. **Determine atomicity scope:** one statement, one transaction, or a multi-system workflow?
6. **List failure modes:** timeouts, conflicts, deadlocks, duplicates, out-of-order events, crashes.
7. **Pick the minimal mechanism:** conditional update, constraint, version, lock, queue, or compensation.
8. **Check retries/idempotency:** can callers repeat requests and could side effects duplicate?
9. **Write controlled tests:** barriers/latches, two real connections, cleanup, and invariant assertions.
10. **Measure post-change:** lock waits, conflicts, retries, transaction durations, event lag, and business errors.
11. **Evaluate trade-offs:** latency, throughput, consistency, operations, and complexity.
12. **Update contracts:** do callers know how to handle conflicts, pending states, and retries?

## 24. Case Exercises and Suggested Solutions

### Exercise 1. Two Requests Buying the Last Item

available = 1. Both requests read 1 and both create reservations.

**Hint:** This is a check-then-act race. Put available >= quantity into an atomic conditional UPDATE or use a row lock inside a transaction. Check row count and non-negative constraint; test with two concurrent connections.

### Exercise 2. Two Requests Adding/Subtracting Balance

Initial balance is 100. One request adds 20, another subtracts 10; final balance is 90.

**Hint:** Likely a lost update from read-modify-write. Use conditional atomic increment/decrement or optimistic versioning. If ledger entries and balance projections exist, update within the corresponding transaction/invariant.

### Exercise 3. Two Doctors Both Turning Off Shifts

Each transaction checks that another doctor is on call, then updates its own row. Eventually nobody is on call.

**Hint:** Likely write skew because the two transactions modify different rows yet violate a shared invariant. Guard the predicate with serializable/locking strategies or model the invariant using a shared row/constraint.

### Exercise 4. Payment Retry After Timeout

Provider authorized the charge, yet the response timed out. Client retries with a new key and creates a second authorization.

**Hint:** Keys must remain stable for the same business intent. Query status or retry with the same key; if outcome is unclear, mark pending/reconciliation instead of assuming the operation never happened.

### Exercise 5. Local Mutex Still Oversells

Application runs three pods, each with its own mutex around inventory updates.

**Hint:** Mutexes coordinate only within a single process. Protect invariants at the database via atomic updates/transactions/constraints or distributed coordination with fencing and clear semantics.

### Exercise 6. Deadlock During Money Transfer

Transaction A locks account A then B; transaction B locks B then A.

**Hint:** Lock in a consistent account ID order, keep transactions short, implement bounded deadlock retries and idempotency. Still monitor deadlock graphs.

### Exercise 7. Events Arrive Out of Order

Consumer receives OrderCancelled before OrderConfirmed due to retries or differing partitioning.

**Hint:** Use aggregateVersion/sequence and a state transition policy; partition by aggregate key if the broker supports per-partition ordering. Ignore stale events or reconcile per contract.

### Exercise 8. Refactor Splits Transaction

Previously deducting inventory and creating a reservation ran in one transaction. After refactoring, two repository methods open separate transactions.

**Hint:** Atomicity changed. Identify invariants and transaction ownership; restore a shared transaction or design explicit workflow/compensation if boundaries must split. Test failure between the two steps.

### Exercise 9. Race Test Using Sleep

A test launches two promises, sleeps 100 ms, and asserts only one reservation succeeded. CI occasionally fails.

**Hint:** Sleep does not control interleaving. Use a barrier/latch or database test hook to synchronize both workers at read/write points; use timeouts only to prevent hangs.

### Exercise 10. Optimistic Conflicts Surge

Version conflicts jump from 1% to 35% after adding more workers updating the same aggregate.

**Hint:** Inspect contention and retry patterns. Consider partitioning queues by aggregate key, serializing certain commands, or using short locks; do not raise retry counts indefinitely. Measure latency and throughput after changing.

## 25. Concurrency and Atomicity Review Checklist

Before merging a change touching state or side effects, ask:

1. Which invariants must hold under concurrent requests/workers?
2. Which module owns the state and has authority to mutate it?
3. Is there any check-then-act or read-modify-write across multiple awaits/queries?
4. Which changes must commit together in a single transaction?
5. Does any transaction span network calls or hold locks too long?
6. Could an atomic statement/constraint protect the invariant more simply?
7. Does optimistic versioning or pessimistic locking fit the contention level?
8. Are there risks of write skew, lost updates, or deadlocks?
9. Do retries have idempotency keys, bounds, and backoff?
10. Can timeouts occur after a side effect already succeeded?
11. Do events have ordering/versions and consumer idempotency?
12. Is a mutex process-scoped or does it truly protect all instances?
13. Do tests simulate concurrency with barriers or multiple real DB connections?
14. Which metrics prove the new mechanism works without creating bottlenecks?

## 26. Summary

Evaluating concurrency changes begins with **invariants and ownership**. Next, identify read/write operations, atomicity scope, and failure modes. An atomic conditional update can handle deducting a single SKU; transactions protect multiple changes in the same database; optimistic versioning fits rare conflicts; pessimistic locks help when serializing short critical sections; multi-system workflows require idempotency, outbox, or compensation.

No single synchronization mechanism is optimal everywhere. Stronger locks reduce races but raise contention; retries improve resilience but can multiply side effects; events decouple processing time yet introduce eventual consistency and ordering concerns; distributed locks coordinate instances yet add failure modes. Choose the smallest mechanism that provably upholds invariants, verify it with controlled concurrency tests, and measure under realistic load.

A safe refactor keeps crystal clear **who owns state, which steps must be atomic, when retries are permitted, and how to recover when a workflow partially completes**. If structural changes erode these guarantees, code may look cleaner while the system becomes less correct and harder to operate.
