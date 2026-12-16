# Assessing Concurrency Risk When Multiple Flows Access Shared State

A store has only **one item** left in stock. Two customers click order almost simultaneously. Both requests read stock as **1**, both check "in stock", both decrement quantity to **0**, and both save the result. The system accepted **two reservations**, even though only one item actually exists. Neither isolated calculation was wrong; the bug came from **how operations interleaved in time** on shared state.

This is a classic risk when **Mutable Data** is accessed concurrently. Modifiable data is not automatically a code smell; many systems need to update orders, inventory, balances, counters, and job statuses. Problems arise when **multiple execution flows observe or write the same state concurrently**, while consistency rules rely on the assumption that check and update steps happen seamlessly without interruption.

In the **Mutable Data** chapter, this lesson focuses on identifying **race conditions**, **lost updates**, **check-then-act**, stale state, and similar risks; distinguishing concurrency in async tasks from multi-thread/multi-process parallelism; and evaluating **source of truth**, **invariants**, **atomic boundaries**, **transactions**, and suitable refactorings. The goal is protecting behavior with tests and operational evidence, not mechanically replacing all mutable data with immutable types or slapping mutexes everywhere.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concurrency**, **parallelism**, **shared state**, and **race conditions**.
2. Explain why **single-event-loop JavaScript** can still suffer race conditions when asynchronous calls interleave.
3. Identify **lost updates**, **check-then-act/TOCTOU**, **stale reads**, **partial updates**, and **duplicate message processing** in a business flow.
4. Determine invariants to preserve, state ownership, and **the unit of work that must be atomic**.
5. Compare **atomic database updates**, **transactions**, **optimistic concurrency/versioning**, **locks**, **share-nothing architectures**, and **idempotency**.
6. Design schedule-forcing tests to reproduce bugs, integration tests against real storage, and measurements supporting risk assessment.
7. Relate Mutable Data to **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** to select context-appropriate refactorings.

## 2. Understanding Concurrency, Parallelism, and Mutable State

### 2.1. Concurrency Does Not Require Two CPUs Executing the Same Instruction

**Concurrency** means multiple tasks making progress concurrently, potentially interleaving steps. **Parallelism** means tasks literally running at the exact same time across separate execution resources. A program can be concurrent without being parallel: task A runs a stretch, awaits I/O, task B runs, then A resumes.

Conditions creating risk:

- There is **shared state** or a shared data source.
- At least two activities can **read or mutate** that state over overlapping time intervals.
- An activity's outcome depends on **the interleaving order** of steps.
- The system lacks a mechanism guaranteeing the consistency business rules require.

Examples: two HTTP requests accessing the same database record, two workers processing the same event, a background job reading a cache while a request updates it, or multiple threads writing shared memory.

### 2.2. JavaScript Can Have Race Conditions Despite One Event Loop

In a typical Node.js process, synchronous JavaScript blocks on the same event loop do not execute statement-by-statement simultaneously. Yet when a function **awaits** I/O, another task can run and alter the same state before the first resumes:

~~~ts
let availableSeats = 1;

async function reserveSeat(): Promise<boolean> {
  if (availableSeats < 1) return false;

  await Promise.resolve(); // Temporarily yields to another microtask.
  availableSeats -= 1;
  return true;
}

const results = await Promise.all([reserveSeat(), reserveSeat()]);
console.log(results);        // [true, true]
console.log(availableSeats); // -1
~~~

Both calls checked **availableSeats = 1** before the **await** point. Both then decremented the count. The outcome violates the **non-negative seat count** rule. This illustrates **asynchronous interleaving on one event loop**, not two CPU cores running the decrement simultaneously.

When an app runs across multiple processes/containers, processes do not share in-memory JavaScript variables by default; yet they can still concurrently read and write **databases, Redis, files, queues, or external services**. With **Worker Threads** and shared memory like **SharedArrayBuffer**, memory-level races also exist, requiring synchronization tools like **Atomics** or message-passing protocols. Both forms must be evaluated for your real runtime environment.

### 2.3. Race Condition Differs from Data Race

A **race condition** is a bug or behavior depending on operation timing/ordering. A **data race** is a stricter concept in multithreaded memory models: conflicting accesses to the same memory location without proper synchronization. Single-threaded async JavaScript can suffer **logical race conditions** across **await** calls even with zero memory-level data races.

Never dismiss bugs by saying "JavaScript is single-threaded so it's safe" or "races only happen with parallel threads".

## 3. Common Risk Categories

| Phenomenon | Typical Scenario | Threatened Invariant |
| --- | --- | --- |
| **Lost update** | Two requests read balance 100, add amounts, and overwrite each other | Every valid update must be reflected in the result |
| **Check-then-act / TOCTOU** | Check stock is available, then decrement after a wait | Accept reservation only while stock suffices at update time |
| **Double processing** | Worker receives the same message again and deducts money/stock twice | One business intent may produce its allowed effect only once |
| **Stale read** | Unrefreshed cache or replica reports "unpaid" | Decisions must rely on a source fresh enough per requirements |
| **Write skew** | Two transactions read a shared condition and update two distinct records | Invariant across **a set of records** must always hold |
| **Partial update** | Saving reservation succeeds while saving order fails | Changes must succeed together if part of one atomic action |
| **Out-of-order events** | Event **confirmed** arrives after **shipped** due to network/queue | Must not overwrite newer state with older state |
| **Mutable aliasing** | Two components hold the same object reference and mutate fields | No one may bypass ownership and invariants |

Not every system needs **immediate consistency** for every piece of data. Page-view counts may tolerate lag or approximate stats; stock levels, balances, or permissions may require stronger guarantees. **Risk severity starts from invariant impact**, not from whether a **let** variable exists.

## 4. Walkthrough Scenario: Two Requests Reserving the Same Stock

Suppose a retail app has requirements:

1. An SKU has a non-negative integer **availableQty**.
2. Reserving stock takes a positive integer **quantity**.
3. Return **success** only after the system has recorded a reservation and sufficient stock existed at acceptance time.
4. Two distinct reservation commands must be counted separately; retrying the same request after a network error **must not reserve a second time**.
5. Each successful reservation must decrement stock by the exact quantity and may create a corresponding reservation record.

These conditions are **illustrative assumptions**. Real products also distinguish available/on-hand/reserved, multi-warehouse stock, reservation expiration, returns, timeouts, payments, and multi-SKU carts. We deliberately focus on one SKU and one warehouse to clarify concurrency bugs.

### 4.1. Fragile Version: Read, Check, Wait, Then Write

~~~ts
type InventoryItem = Readonly<{
  sku: string;
  availableQty: number;
}>;

interface InventoryStore {
  load(sku: string): Promise<InventoryItem>;
  save(item: InventoryItem): Promise<void>;
}

async function reserveUnsafe(
  store: InventoryStore,
  sku: string,
  quantity: number,
  afterRead: () => Promise<void> = async () => {}
): Promise<boolean> {
  const item = await store.load(sku);
  if (item.availableQty < quantity) return false;

  await afterRead(); // Interleaving point: I/O, lock wait, or other work.
  await store.save({
    ...item,
    availableQty: item.availableQty - quantity
  });
  return true;
}
~~~

The function looks reasonable for a single request. Yet **load → check → save** is **three separate steps**, not one atomic operation. Between the two **await** calls, another request can read or write the same SKU.

Here, the **InventoryStore** signature provides no guarantee that save detects record modifications. If saving merely "overwrites with the old snapshot", every check inside **reserveUnsafe** held only **at read time**, not necessarily at write time.

### 4.2. Interleaving Order Letting Both Requests Succeed

Suppose initial stock is **1**, and requests A and B each reserve **1**:

| Step | Request A | Request B | Stored Stock |
| --- | --- | --- | ---: |
| 0 | – | – | 1 |
| 1 | Reads **availableQty = 1** | – | 1 |
| 2 | – | Reads **availableQty = 1** | 1 |
| 3 | Checks sufficient, computes 0 | – | 1 |
| 4 | – | Checks sufficient, computes 0 | 1 |
| 5 | Writes 0, returns success | – | 0 |
| 6 | – | Writes 0, returns success | 0 |

Result: **both requests succeed**, yet final stock **0** reflects only one unit deducted. If the system proceeds to create two reservations or accept two orders, it has **oversold fulfillable inventory**.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Inventory store
    participant B as Request B
    A->>DB: load(SKU) → 1
    B->>DB: load(SKU) → 1
    A->>A: Check sufficient stock
    B->>B: Check sufficient stock
    A->>DB: save(availableQty=0)
    DB-->>A: OK
    B->>DB: save(availableQty=0)
    DB-->>B: OK
~~~

**The bug does not depend on line count or function names.** Splitting **reserveUnsafe** into smaller helpers, or adding an **InventoryValidator** that merely checks quantity before save, does not fix atomicity.

### 4.3. Two Distinct Bug Variants

With initial stock **1**, both A and B succeeding exhibits **check-then-act leading to oversell**. With initial stock **2**, two requests both subtract **1** and both write **1**, leaving final stock **1** instead of **0**: that directly exhibits a **lost update**.

Same code pattern, different invariant violations. To assess impact, check how the system records **reservations**, **orders**, **balances**, and downstream side effects after returning success.

## 5. Schedule-Forcing Tests: Reproducing Races Without Luck

A unit test calling **Promise.all** repeatedly without forcing two flows to read the same snapshot may **fail to reproduce the bug**, creating false confidence. Use a **barrier** in tests to guarantee both requests pass the read step before either writes.

### 5.1. Fake Store Intentionally Lacking Conflict Control

~~~ts
class FakeInventoryStore implements InventoryStore {
  private item: InventoryItem = {
    sku: "SKU-A",
    availableQty: 1
  };

  async load(sku: string): Promise<InventoryItem> {
    if (sku !== this.item.sku) throw new Error("UNKNOWN_SKU");
    return { ...this.item }; // Both callers receive separate snapshots.
  }

  async save(item: InventoryItem): Promise<void> {
    this.item = { ...item }; // Overwrites without comparing version.
  }
}

function createAfterReadBarrier(expected: number): () => Promise<void> {
  let arrived = 0;
  let release!: () => void;
  const gate = new Promise<void>(resolve => {
    release = resolve;
  });

  return async () => {
    arrived += 1;
    if (arrived === expected) release();
    await gate;
  };
}
~~~

This is an **in-memory fake store for testing**, not a full simulation of database transactions. The barrier solely controls ordering to prove a design lacking conflict control can produce wrong results.

### 5.2. Characterization Test Proving the Existing Bug

~~~ts
import assert from "node:assert/strict";

const store = new FakeInventoryStore();
const afterRead = createAfterReadBarrier(2);

const results = await Promise.all([
  reserveUnsafe(store, "SKU-A", 1, afterRead),
  reserveUnsafe(store, "SKU-A", 1, afterRead)
]);

assert.deepEqual(results, [true, true]);
assert.equal((await store.load("SKU-A")).availableQty, 0);
// Both calls report reservation succeeded even though only one item existed.
~~~

These assertions **deliberately confirm the buggy behavior** to reproduce the root cause. They **are not acceptance tests for the desired behavior**. After fixing, business tests must assert **at most one request succeeds** when stock is 1, and recorded reservations match successes.

Barriers make bugs reproducible without adding **sleep 100 ms** or running thousands of trials. Still, in-memory tests never replace integration tests with **real databases and concurrent workers**, since locking, transactions, and isolation depend on storage technology.

## 6. First Step to Fix: Define Invariants and Source of Truth

Before picking mutexes or transactions, state the exact rule:

> For each SKU, the system must never accept total reservations exceeding truly reservable stock; an accepted request must be recorded consistently and never processed twice on retry.

In the example system, clarify:

- Where is stock's **source of truth**: transactional database, standalone inventory service, or cache only?
- Who can **decrement availableQty**, release reservations, or adjust stock after counts?
- **Must the reservation record be written in the same transaction as stock?**
- If recording the reservation fails, is stock rolled back?
- Do multiple SKUs or warehouses need updating as an atomic group?
- Are external systems involved, such as payment gateways or WMS, that cannot share a database transaction?
- Can callers **retry** after timeouts without knowing whether the prior request succeeded?

**Invariants and atomic units** dictate the technique. Locking one in-process variable when the source of truth sits in a multi-process database is usually insufficient. Conversely, adding distributed locks for an unimportant local counter adds needless complexity.

### 6.1. Decision Boundary Diagram

~~~mermaid
flowchart TD
    A["Stock reservation request"] --> B["Validate quantity and permissions"]
    B --> C["Inventory source of truth"]
    C --> D["Conditional stock decrement"]
    D --> E{"Reservation succeeded?"}
    E -->|No| F["Out of stock / conflict / deterministic error"]
    E -->|Yes| G["Persist reservation and result"]
    G --> H["Emit event via reliable mechanism if needed"]
~~~

This is a **conceptual** flow, not a promise that all steps share one transaction. Within one database, **decrementing stock and inserting the reservation** usually belong in the same transaction. Across services, consistency policies, compensation, and idempotency must be designed per requirements.

## 7. Approach 1: Conditional Atomic Update in the Database

If stock lives in a relational database, instead of **read, compute, overwrite**, a **conditional UPDATE** lets the database decide based on current state. Illustrative PostgreSQL-style SQL:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_qty >= :quantity
RETURNING available_qty, version;
~~~

Inside **one UPDATE statement**, checking sufficient stock and decrementing quantity are evaluated under the database's concurrency control on the updated row. When two transactions try to decrement the same SKU, the database serializes/resolves the write conflict rather than letting both blindly overwrite from stale snapshots.

If the statement **updates zero rows**, stock may be insufficient or the SKU may not exist; the app must distinguish them per contract if user responses differ. Always validate **quantity is a positive integer**, rejecting negatives or 0 so a deduction statement never turns into a stock increase.

**Crucially:** an atomic UPDATE protects only **that row's stock deduction**. If you also insert a reservation in another table, emit an event, or write an order, analyze **the whole consistency boundary**, rather than assuming the entire business operation is atomic.

### 7.1. Recording Reservation in the Same Transaction

~~~sql
BEGIN;

-- Application must verify exactly one row was returned.
UPDATE inventory
SET available_qty = available_qty - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_qty >= :quantity
RETURNING available_qty, version;

-- Execute only when UPDATE succeeded.
INSERT INTO reservations (
  reservation_id, sku, quantity, status
) VALUES (
  :reservation_id, :sku, :quantity, 'active'
);

COMMIT;
~~~

This is **SQL workflow pseudocode**, not a directly runnable script: the application must check **UPDATE** output, handle insufficient stock with **ROLLBACK**, and ensure **INSERT** never runs if UPDATE failed. Any error inserting the reservation must **roll back both operations** as a true transaction. Conflict handling and isolation must be verified on the real database.

Calling a payment gateway or sending email **does not participate in the database transaction**. Handle those via suitable patterns like outboxes, message delivery, idempotency, or compensation depending on policy.

### 7.2. Moving the Same Broken Logic into a "Clean" Class Is Not Enough

~~~ts
class InventoryService {
  constructor(private readonly store: InventoryStore) {}

  reserve(sku: string, quantity: number): Promise<boolean> {
    return reserveUnsafe(this.store, sku, quantity);
  }
}
~~~

Naming an **InventoryService** does not make **read-check-write** atomic. If a class simply forwards broken logic, Extract Class or Move Method may improve code organization without **eliminating the race condition**.

## 8. Approach 2: Optimistic Concurrency and Versioning

When an entity is loaded, edited, and saved back, **optimistic concurrency control** uses a version field to write only if data has not changed since read time:

~~~sql
UPDATE inventory
SET available_qty = :new_available_qty,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND available_qty >= :quantity
RETURNING version;
~~~

The application read **available_qty** and **version**, verified sufficient stock, computed **new_available_qty = available_qty - quantity**, and submitted those values. If another request updated the row first, **version** no longer matches: zero rows update, and the request must handle the **conflict** instead of silently overwriting.

### 8.1. Distinguishing Conflicts from Out-of-Stock

An update returning **0 rows** can mean:

- SKU does not exist.
- Version changed due to another transaction.
- Current quantity is no longer sufficient.

The application may need to reload the source of truth to distinguish them per policy. **Never retry infinitely** with stale data. On retry, **reload state, re-evaluate business conditions**, cap attempts, and handle failures appropriately. Under high load, retry strategies should use backoff and monitor conflict rates.

### 8.2. Optimistic Locking Does Not Protect Every Multi-Row Invariant

A row's version prevents lost updates on that row. Yet if a decision spans **multiple distinct rows** (e.g. at least one doctor must stay on call, or total limit across multiple wallets), two transactions can modify separate rows while each version check passes. That can cause **write skew** under certain isolation levels. Evaluate transaction isolation, row/range locks, constraints, or redesign consistency units to protect **cross-record invariants**.

## 9. Approach 3: Locks, Serialization, and Narrowing Sharing Scope

### 9.1. Mutexes Can Make Sense for In-Process State

If a cache or counter **truly exists within a single process** and multiple async tasks interleave, a keyed mutex can encapsulate read–check–write:

~~~ts
interface AsyncMutex {
  runExclusive<T>(work: () => Promise<T>): Promise<T>;
}

async function reserveWithLocalMutex(
  mutex: AsyncMutex,
  store: InventoryStore,
  sku: string,
  quantity: number
): Promise<boolean> {
  return mutex.runExclusive(async () => {
    const item = await store.load(sku);
    if (item.availableQty < quantity) return false;
    await store.save({
      ...item,
      availableQty: item.availableQty - quantity
    });
    return true;
  });
}
~~~

**AsyncMutex** is an illustrative contract, not an included implementation; do not treat this snippet as a ready-made lock. It protects correctly only when **every relevant writer uses the same mutex for the same state**, locks release even on exceptions, and data lives entirely within the mutex's control. With multiple app instances sharing a database, **per-process mutexes are insufficient**.

One global mutex across all SKUs can also cause needless contention. Where valid, per-SKU mutexes reduce contention, though lock lifecycle, deadlock prevention, and responsibility partitioning must be designed cleanly.

### 9.2. Distributed Locks Do Not Guarantee Correctness by Default

A distributed lock can coordinate processes, yet requires handling **TTLs, disconnects, lease expiration mid-task, stale lock holders continuing writes, fencing tokens, and source-of-truth validation**. When the database supports conditional UPDATEs, that is usually simpler for invariants living in the database. Do not slap on a Redis lock as a "band-aid" without proving it blocks all competing write paths.

### 9.3. Keyed Serialization or Actors/Queues

A system can route every request for a given SKU to a sequentially executing consumer, or use an actor owning private state and processing messages. This **reduces shared state** and simplifies decisions, provided the system guarantees **only one valid owner** at a time.

When consumers scale, fail over, or rebalance partitions, handle **ownership, duplicate messages, and state recovery**. Queues do not automatically make business operations "exactly once". Corresponding idempotency and persistence are still required.

## 10. What Risks Does Immutable Data Reduce, and What Does It Not?

**Immutability** prevents one part of a program from silently mutating an object read by another. With data copies and pure functions, transformations become easier to reason about and test:

~~~ts
type InventorySnapshot = Readonly<{
  sku: string;
  availableQty: number;
  version: number;
}>;

function reservePure(
  state: InventorySnapshot,
  quantity: number
): InventorySnapshot {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("INVALID_QUANTITY");
  }
  if (state.availableQty < quantity) {
    throw new Error("OUT_OF_STOCK");
  }
  return {
    ...state,
    availableQty: state.availableQty - quantity
  };
}
~~~

**reservePure** never mutates input **state** and is easy to test. Yet if **two requests both read snapshot version 4**, both can still compute two valid new objects **from the same stale data**. **In-memory object immutability does not solve commit conflicts at the source of truth.**

Pure-function results must be committed through an appropriate mechanism, such as **version-based compare-and-swap**, conditional updates, or transactions. When using TypeScript `Readonly`, remember it checks at compile time rather than freezing at runtime; objects containing nested references can remain mutable.

### 10.1. Copying Data Instead of Sharing References

In event-driven systems, you can pass **snapshots, immutable events, or value-only messages** instead of sharing a single mutable object across modules. That clarifies who has authority to change state. However, copies can be **stale**; consumers must account for versions and replication lag.

### 10.2. One Owner for State Transitions

An **Order** with **confirm()**, **capture()**, and **ship()** APIs can guard transitions within one object. Yet if two requests load **two Order instances** from the same database, each instance stays internally valid while their writes still conflict. **Encapsulate Field/Move Method** protects local invariants; **persistence concurrency control** protects consistency across multiple writers.

## 11. Idempotency: Requests and Messages Can Be Reprocessed

A request reaching a server may succeed while the client times out waiting for the response. The client retries the same request. If the server reserves more stock on each receipt, two executions deduct stock twice for **a single user intent**.

**Idempotency** means when reprocessing **the same command with the same identifier**, the system produces no extra business effects beyond the accepted execution under the contract.

### 11.1. One Identifier per Reservation Command

~~~ts
type ReserveCommand = Readonly<{
  requestId: string;
  sku: string;
  quantity: number;
}>;

type ReserveResult =
  | Readonly<{ status: "reserved"; reservationId: string }>
  | Readonly<{ status: "out_of_stock" }>;

interface InventoryReservationPort {
  reserveOnce(command: ReserveCommand): Promise<ReserveResult>;
}
~~~

**reserveOnce** is only a contract: implementations must detect already-processed commands and return results per policy. A common technique is a **unique constraint on requestId scoped by tenant/caller**, saving the result and updating stock in **the same transaction** when stored in the same database.

If two requests share **requestId** yet carry different **sku/quantity** payloads, have a policy detecting **key reuse with mismatched payload**; never silently treat them as the same valid command. Idempotency records also have lifecycles, retention policies, and key scopes.

### 11.2. Processing Order Matters

It is insufficient to **decrement stock first and only then check if requestId already exists**: duplicate requests could cause effects before detection. Design "claiming" the request, processing, and recording the result as **one consistent workflow**, e.g. inside one database transaction with unique constraints and proper conflict handling.

**Exactly-once delivery** at message-transport level should never be assumed blindly. Real systems typically provide **at-least-once delivery**, so handlers need **idempotency** or business reconciliation. Idempotency also does not replace stock contention control across **two distinct requestIds**: both problems must be solved.

## 12. Events, Caches, and Replicas: Decisions Based on Which State?

A system can maintain multiple copies of state:

- **Primary database** holds authoritative stock.
- **Cache** speeds up displaying counts yet can lag behind updates.
- **Read replica** serves queries with replication lag.
- **Search index** holds copies for filtering and sorting.
- **Event stream** delivers changes to consumers at varying times.

All of these can be useful, yet not all are sufficient for deciding whether **a reservation succeeds**.

### 12.1. Stale Reads and TOCTOU via Cache

If an API reads a cache showing **availableQty = 1** and returns success before updating the database, multiple requests can accept based on stale cache state. Caches can show **estimates**, while reservation acceptance must rely on a source with matching consistency guarantees.

When fresh data is mandatory, read or update at the authoritative source. Never set a tiny TTL and assume the race vanished: **small delay does not equal atomicity**.

### 12.2. Out-of-Order Events

Suppose a consumer receives **StockAdjusted(version 7)** before **StockAdjusted(version 6)**. Simply overwriting state from every event lets version 6 revert the consumer to older state. Use **version/sequence**, idempotent application rules, or keyed event processing. Check where ordering is guaranteed—per partition, per source, and across retries.

### 12.3. Transactional Outbox for Events Tied to Database Changes

When needing both to save a reservation and emit an event, do not naively assume **save DB → publish message** is atomic. If the process crashes in between, the reservation is saved while the event is lost. A **transactional outbox** writes the event record inside the same transaction as the business change; a separate publisher relays events later with retries and deduplication.

An outbox helps avoid **losing emission intent** within a single database boundary, yet consumers still need idempotency and the system needs backlog, ordering, and replay monitoring.

## 13. Verifying With Concurrency Tests at the Real Storage Layer

Barrier-based unit tests in Section 5 show **a design lacking conflict control can fail**. To verify the fix, test where synchronization actually operates.

### 13.1. Integration Test Contract for Atomic Reservations

~~~ts
// Test pseudocode: db and seedFixture are provided by the integration test suite.
await seedFixture({
  sku: "SKU-A",
  availableQty: 1
});

const [first, second] = await Promise.all([
  db.reserveAtomic({
    requestId: "REQ-A",
    sku: "SKU-A",
    quantity: 1
  }),
  db.reserveAtomic({
    requestId: "REQ-B",
    sku: "SKU-A",
    quantity: 1
  })
]);

const successCount = [first, second]
  .filter(result => result.status === "reserved").length;

assert.equal(successCount, 1);
assert.equal(await db.availableQty("SKU-A"), 0);
assert.equal(await db.activeReservationCount("SKU-A"), 1);
~~~

This is **integration test pseudocode**: **seedFixture**, **db.reserveAtomic**, **availableQty**, and **activeReservationCount** are hypothetical APIs not implemented here. When running for real, use an appropriate database/test container, two connections with overlapping transactions, and scheduling barriers if needed so tests reliably hit contention.

Tests must also verify **two distinct commands** and **a retried requestId** separately, because atomic stock updates do not guarantee idempotency automatically.

### 13.2. Minimum Invariant-Driven Test Matrix

| Scenario | Outcome to Protect |
| --- | --- |
| One request reserves 1 from stock 1 | Succeeds, stock 0, one reservation |
| Two distinct requestIds each reserve 1 from stock 1 | **Only one** succeeds |
| Two distinct requestIds each reserve 1 from stock 2 | Both succeed, stock 0, two reservations |
| Repeated requestId with same payload after timeout | Returns finalized result, no further stock deduction |
| Repeated requestId with different payload | Reports conflict per contract, never silently processes differently |
| Inserting reservation fails after decrementing stock | Transaction rolls back or compensation behaves per design |
| Version changed before write | Conflict detected; stale snapshot does not overwrite |
| Process restarts after commit before response | Retry still does not create a second reservation |
| Late or duplicate event | Does not roll projection backwards into stale state |
| Out of stock vs. unknown SKU | Returns exact error type if contract distinguishes them |

Do not rely on tests passing in one lucky run. Create **intentional interleavings**, use real transactions, and test under the isolation levels your system uses. Test behavior also depends on DBMS, connection pool settings, and mocking; document the environment.

### 13.3. Stress Tests Help Without Giving Absolute Proof

Stress testing many concurrent requests uncovers rare bugs and measures throughput, conflict rates, and timeouts. Yet **10,000 runs with zero errors** never proves code is safe under every ordering. Combining controlled tests, invariant analysis, transaction boundaries, and production observability is far stronger.

## 14. Choosing Techniques by Sharing Scope and Level

| Context | Typically Suitable Approach | What Must Be Verified |
| --- | --- | --- |
| Local state in one event loop, all writers controlled | Avoid holding state across **await**, internal mutex/queue, or synchronous update functions | No bypassing writers, no other processes |
| Multiple requests writing one DB row | **Conditional UPDATE**, CAS/version, or transaction | Conditions and update are genuinely atomic; conflicts handled properly |
| Multiple rows must change together | **Transaction**, constraints, or adjusting aggregate boundaries | Isolation level and cross-row invariants |
| Multiple processes or pods sharing storage | Concurrency control at **source of truth** | Local locks not mistaken for system-wide locks |
| Messages may be redelivered | **Idempotency keys**, deduplication, processed-state tracking | No duplicate effects; valid payload matching |
| DB updates paired with event emission | **Transactional outbox** or equivalent durable mechanism | No lost events, controlled retries/duplicates |
| Multiple actors owning isolated state | Single-writer ownership, message passing | Failover, partitions, recovery, and versioning |
| Read/display data can tolerate lag | Immutable snapshots, caches/projections | Which decisions are permitted to use lagging data |

These techniques are not mutually exclusive. A reservation system often needs **atomic updates + transactions + idempotency**; if events exist, it also needs an outbox and idempotent consumers. Adding one abstraction layer or one lock alone cannot substitute for those guarantees.

## 15. Verifying With Metrics and Change History

Risk assessment should not rely solely on asking "are mutable variables used?". Inspect supporting evidence:

| Signal | Question It Helps Answer | Limitation |
| --- | --- | --- |
| Write sites targeting the same state | Are there update paths outside the owner? | Some writers may hold valid distinct responsibilities |
| Window between read and write | Is the contention window wide? | Narrow windows can still race |
| Version conflict / deadlock / retry rate | Is contention affecting operations? | Retry counts also depend on load and strategy |
| Reservations/orders mismatching stock | Are business invariants breaking? | Distinguish stock adjustments, expired holds, and bugs |
| Duplicate message processing counts | Is idempotency actually catching repeats? | At-least-once delivery normally generates duplicates |
| Outbox backlog / projection lag | Is read information significantly stale? | Lag may be acceptable under SLA |
| PR history editing many places | Are concurrency rules duplicated or lacking an owner? | Large PRs alone do not prove Shotgun Surgery |
| Difficulty writing reproducing tests | Can interleavings and invariants be controlled? | Unit tests cannot reproduce DB isolation |
| Processing latency and regression bugs | Did refactoring lower risk while preserving performance? | Must compare equivalent loads, infra, and request mixes |

A metric like **oversell error rate** near 0 is encouraging, yet never substitutes for proving **read–check–write** operations are properly protected. Rare bugs often surface only at peak traffic.

### 15.1. A Qualitative Risk Scoring Framework

| Factor | Lower Risk | Higher Risk |
| --- | --- | --- |
| Impact of error | Cache or metrics recomputable | Double charge, data loss, negative stock, wrong permissions |
| Sharing level | One controlled writer | Multiple processes/workers or services writing concurrently |
| Operation span | Single atomic update | Read, await I/O, multi-step write |
| Existing guarantees | Tested constraints/versions/transactions | Relies solely on application-level checks |
| Detection/recovery | Clear logs, reconciliation, rollback | Untracked corrupted states or irreversible side effects |

This is an **investigation prioritization framework**, not a scientific score. A rare bug capable of **double-charging customers** still warrants top priority.

## 16. Relationship to Other Code Smells

| Code Smell | Relationship to Mutable Data and Concurrency | How to Verify |
| --- | --- | --- |
| **Long Method** | Long flow checks, awaits I/O, and mutates many fields; careless refactoring can hide contention windows | Identify atomic boundaries before Extract Method |
| **Large Class** | Class owns many mutable fields and writers with different lifecycles | Which state groups share invariants, and who really owns them? |
| **Duplicate Code** | Multiple places repeat "if in stock then decrement", each guarding differently | Can one reserve operation with an atomic contract be centralized? |
| **Feature Envy** | External service deeply reads Inventory/Order state and edits fields itself | Which decisions belong in the state owner/aggregate? |
| **Shotgun Surgery** | Adding idempotency or versioning requires editing scattered writers | Should update paths narrow behind one consistent API? |

**Moving a method into an entity does not eliminate races.** An entity can guard invariants in memory while two overlapping transactions still overwrite each other on save. **Extracting classes or using Immutable Data does not eliminate concurrency either**: copies of stale data can still be overwritten. Refactoring must target **the exact level of source of truth and consistency**.

### 16.1. Fragmentation from Splitting Functions

~~~ts
async function reserveFragmented(
  store: InventoryStore,
  sku: string,
  quantity: number
): Promise<boolean> {
  const snapshot = await store.load(sku);
  if (snapshot.availableQty < quantity) return false;
  await store.save({
    ...snapshot,
    availableQty: snapshot.availableQty - quantity
  });
  return true;
}
~~~

Splitting the steps above into **loadState**, **checkStock**, **applyReservation**, and **saveState** can make the main function shorter without **turning four operations into one transaction**. Express clear business signatures like **reserveAtomic** where consistent updates can truly be enforced.

### 16.2. Wrongly Merging Responsibilities

Dumping inventory, payment, event, and shipping logic into one giant **OrderManager** can make updates more tangled without increasing atomicity across services. Preserve clear responsibility boundaries while designing **cross-boundary coordination and consistency mechanisms**.

## 17. Safe Refactoring Process When Shared State Is Detected

### Step 1. Describe the Possible Wrong Behavior

E.g.: "If two distinct requests reserve the last item concurrently, both can receive success." Stating **which outcome is forbidden** is far clearer than saying "there is a race condition somewhere".

### Step 2. Map All Writers and State Storage Sites

Find APIs, background jobs, event consumers, batch imports, admin tools, ORMs, and scripts modifying the same SKU. Note how many processes/pods run, whether caches/replicas exist, and whether every writer uses the same update path.

### Step 3. Write Down Invariants and Required Consistency Level

Define when success may be returned, which states must commit together, and which data is display-only and can lag. Do not apply heavy locking to every read replica if business rules do not require it.

### Step 4. Build Tests That Reproduce the Bug

Use barriers/controlled schedulers to force two requests to read the same state; write a characterization test proving the bug and tests for the new expectation. For persistence, add integration tests running concurrent transactions.

### Step 5. Choose the Appropriate Atomic Unit and Mechanism

For one DB row: consider **conditional UPDATE**. For updating entity snapshots: **version/CAS**. When multiple tables must commit together: **transactions**. For message retries: **idempotency**. Across services: select fitting coordination and recovery mechanisms instead of assuming local locks suffice.

### Step 6. Restrict Write Authority and Refactor Incrementally

Expose an accountable update API like **InventoryRepository.reserveAtomic()**; migrate consumers one by one. Remove **save(staleSnapshot)** paths once no longer valid under contracts. Keep quantity/type validation at boundaries and business invariants with the owner.

### Step 7. Verify Side Effects and Retries

Ensure duplicate requests never deduct stock twice; reservations and stock commit together when forming one atomic unit; events are never lost or applied out of order; failures/timeouts recover per contract.

### Step 8. Re-Measure Over Real Changes

Monitor version conflicts, retry rates, inventory discrepancies, latency, and throughput. Re-read as a reviewer: "Do I know exactly where decisions are made and how operations are protected?" If the new architecture is overly complex or locks bottleneck all inventory, rebalance.

## 18. Common Misconceptions

**"Node.js is single-threaded so there are no races."** False. Async tasks interleave after awaits; multiple processes also share databases and message brokers.

**"Using Promise.all gives parallelism."** Not necessarily. It lets tasks progress concurrently; whether actual parallel execution occurs depends on task type and runtime.

**"const/readonly makes it thread-safe."** False. **const** prevents reassigning bindings; TypeScript **Readonly** does not prevent conflicts when multiple snapshots commit concurrently. Nested objects can also remain mutable.

**"Checking stock before save is enough."** Insufficient if another request alters the same state between check and update. Conditions must be checked at **the atomic update point**.

**"Adding a mutex in the service protects every pod."** False. In-memory mutexes typically coordinate tasks within one process/instance. Shared sources require mechanisms at the source of truth or proven distributed coordination.

**"Transactions prevent every anomaly by default."** False. Protection depends on isolation level, data constraints, read/write patterns, and multi-row invariants.

**"Immediately retry conflicts until success."** Bad idea. Cap attempts, reload and re-evaluate policies, use backoff, and consider side-effect impacts.

**"A request only runs once."** Cannot be assumed. Timeouts, queue retries, and failovers cause reprocessing; design idempotency wherever business rules require.

**"Passing concurrency tests guarantees absolute safety."** No. Tests cover specific schedules and environments. Understand invariants, DB mechanisms, and write paths outside tests.

**"Making everything immutable solves everything."** No. Immutability clarifies in-memory transformations, yet committing stale snapshots to a source of truth still requires versioning/atomicity.

## 19. Scenario Exercises and Suggested Answers

### Exercise 1. Two Balance Increments

An account has balance **100**. Request A adds **10**, request B adds **20**; both read 100 and sequentially write **110** and **120**.

**Hint:** Final result may be 110 or 120 instead of 130: **lost update**. If balance lives in a DB, consider atomic arithmetic updates or transactions with concurrency control. For money, also guard units, overflow, authorization, and transaction history.

### Exercise 2. One Node.js Process, Two Async Calls

`reserveSeat` checks seats before `await`, then decrements count. A teammate says "it can't race because Node runs one thread".

**Hint:** Both calls can pass the check before yielding to the event loop, then both decrement upon resuming. This is a **logical race condition** from interleaving, requiring no two threads executing JS concurrently.

### Exercise 3. Already Using Readonly—Why Still Buggy?

Two workers both load **InventorySnapshot(version=5, stock=1)**, create two new objects via pure functions, and sequentially write them to the DB.

**Hint:** Each object is separately immutable, yet both computations relied on **the same stale state**. Use **compare-and-swap/versioning**, atomic updates, or suitable transactions. Readonly does not arbitrate commit conflicts.

### Exercise 4. Should a Distributed Lock Be Added?

An app runs eight pods sharing PostgreSQL to decrement stock for an SKU. The team plans to add a Redis lock, even though the current operation is already a single conditional UPDATE.

**Hint:** Check whether the UPDATE already enforces invariants and all writers use it. If sufficient, a distributed lock adds complexity, TTLs, failure modes, and latency without raising needed guarantees. If rules span multiple external sources, analyze separately; do not decide solely from pod count.

### Exercise 5. Retry After Timeout

A client sends **reserve(requestId=ABC)**; the server commits, yet the response is lost. The client retries with the same requestId.

**Hint:** The system must recognize the already-processed request and return the contracted result **without decrementing stock a second time**. Use durable dedupe/idempotency, typically inside the same transaction. Two distinct requestIds must still legitimately compete for stock.

### Exercise 6. Two Tables Updated Together

Transaction A updates **inventory** successfully, then inserting into **reservations** fails. Code returns an error, yet stock was already deducted.

**Hint:** If business rules require both changes to take effect together, execute inside one proper transaction rolling back on failure. If components span separate systems, use compensation/reconciliation rather than assuming global transactions exist.

### Exercise 7. Two Staff on Shift

The rule "at least one person is always on shift" spans two records. Transaction A sees B is on shift and marks A off; Transaction B sees A is on shift and marks B off. Each transaction updates only its own row.

**Hint:** This illustrates **write skew**: individual rows update without row-level conflict, yet the **set-level** invariant breaks. Use appropriate isolation levels/constraints/locks or redesign the consistency unit protecting the shared rule; per-row versioning alone may not suffice.

### Exercise 8. Events Arriving Out of Order

A projection receives **OrderStatusChanged(version=9, shipped)** before **version=8, confirmed**. The handler updates by overwriting state from every event.

**Hint:** Applying version 8 later regresses the projection back to confirmed. Consumers should compare versions, define event-acceptance rules, and handle missing versions per contract. If lost events need recovery, do not simply discard smaller versions without gap-handling mechanisms.

## 20. Summary

**Mutable Data becomes a concurrency risk when multiple activities can read or write the same state source, while a business decision requires individual steps to stay consistent with one another.** Few lines of code, a single event loop, clean getters/setters, or immutable objects do not prove safety on their own.

Start from **invariants, source of truth, all write paths, and forbidden outcomes**. Build tests with controlled interleavings to prove bugs, then choose **conditional UPDATEs, transactions, optimistic concurrency, properly scoped mutexes, single-writer ownership, idempotency, or outboxes** matching your environment and required consistency. In particular, distinguish **two distinct requests competing for resources** from **one request processed repeatedly**, as they demand complementary guarantees.

In the Code Smell module, good refactoring makes **where update responsibility lives clearer, wrong behavior harder to trigger, and change cost controlled through tests and evidence**, rather than blindly adding layers, locks, or immutability by formula.
