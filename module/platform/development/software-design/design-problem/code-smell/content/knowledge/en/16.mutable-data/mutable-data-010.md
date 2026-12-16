# Weighing Copy Costs and Performance Requirements Before Changing Data Models

A team identifies the **Mutable Data** code smell in an inventory management module: an array of products is shared across multiple services, callers can mutate quantities directly, and previously read data is sometimes unexpectedly lost. The team proposes switching all state to immutable by **copying the entire list after every operation**. That approach can make behavior more predictable, yet if the list holds hundreds of thousands of lines with many updates per second, memory allocation, array traversal, and garbage collection costs can become substantial.

Conversely, keeping **everything mutable** merely for speed is also dangerous: shared aliases, uncontrolled updates, race conditions, and silently mutated snapshots can cause hard-to-trace data bugs. A sound decision is not picking an extreme, but identifying **which invariants need protection, how large the data is, read/write frequency, how many versions must be kept, and which performance requirements have been measured**.

This lesson belongs to the **Mutable Data** chapter of the Code Smell module, focusing on **weighing copy costs before changing data models**. We will identify mutation risks, compare state storage patterns in TypeScript, analyze complexity, build tests and measurement plans, and pick refactorings from context rather than rules like "immutable is always better" or "copying is always slow".

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **controlled mutation** from **uncontrolled shared mutable state**, and explain why only the latter is a strong code-smell candidate.
2. Analyze the costs of **full copying**, **shallow copying with structural sharing**, **batch updates**, and **in-place updates**.
3. Identify impacts on **CPU, memory, GC, p95/p99 latency, retained version count, and read/write performance**.
4. Understand limits of **Readonly**, **Object.freeze**, **Map**, nested reference types, and alias control.
5. Design tests preserving business invariants, observable behavior, before–after snapshots, and storage-layer write contention.
6. Choose refactorings from **measurable evidence and real requirements**, rather than arbitrary line-count thresholds or subjective beliefs.

## 1. Mutable Data: The Problem Is Write Authority, Not Assignment Syntax

**Mutable data** is data whose state can change after creation. That is not inherently wrong: network buffers, bounded caches, internal counters, or temporary algorithm workspaces routinely need mutation to achieve acceptable efficiency.

The code smell appears when multiple components **hold references to the same modifiable object** without a clear contract on:

- **Who owns write authority** and when writing is allowed.
- **Invariants** that must hold after every change.
- **Who holds snapshots** and whether those snapshots are allowed to change.
- **Action ordering and side effects** when data changes.
- **Concurrent updates** across requests, tasks, or processes.
- **Undoability, auditing, and bug reproduction** from prior states.

Example:

~~~typescript
type MutableStockLine = {
  sku: string;
  available: number;
};

const sharedStock: MutableStockLine[] = [
  { sku: "BOOK-1", available: 10 }
];

function reserveWithoutGuard(sku: string, quantity: number): void {
  const line = sharedStock.find(item => item.sku === sku);
  if (line) line.available -= quantity;
}

// A caller keeps a reference thinking it represents data at read time:
const previousStock = sharedStock;
reserveWithoutGuard("BOOK-1", 3);

console.log(previousStock[0].available); // 7, no longer the snapshot of 10.
~~~

Here **previousStock** is not a copy. It is only an **alias** pointing to the same array. If another operation deducts 20, quantity goes negative because the function lacks validation. The issue is **unbounded mutation**, not the subtraction operator itself.

### 1.1. Questions to Verify Before Refactoring

| Observation | Question to Ask | Do Not Jump to Conclusions |
| --- | --- | --- |
| Assignments or array pushes exist. | Is this array confined to a short scope or shared across callers? | "Mutation equals a code smell." |
| Bug caused by snapshot changing after creation. | Which references share nested objects? | "Just use spread and it's fixed." |
| Dozens of setters on a domain entity. | Do setters allow breaking invariants? | "Switching everything to deep copy is safe." |
| Hot loop updates a counter. | Does the counter escape ownership scope? | "Must allocate a new object on every iteration." |
| Multiple requests update the same record. | Is contention in memory or in the database? | "Immutable will automatically stop race conditions." |
| Large collection storing history. | How many versions stay alive at once, and where do updates hit? | "Structural sharing is always O(1)." |

**Diagnostic duty:** identify data risks and ownership first, then check which state organization meets performance needs.

## 2. Defining "Copy Cost" Accurately

When saying **"copy an object"**, distinguish at least four operations.

### 2.1. Reference Assignment: Not Copying Data

~~~typescript
const original = [{ sku: "A", available: 5 }];
const alias = original;

alias[0].available = 2;
console.log(original[0].available); // 2
~~~

Reference assignment is cheap, yet creates no independent snapshot. **original** and **alias** share both array and elements.

### 2.2. Shallow Copy: New Container, Shared Elements

~~~typescript
const original = [{ sku: "A", available: 5 }];
const shallow = original.slice();

shallow.push({ sku: "B", available: 8 });
console.log(original.length); // 1: separate arrays.

shallow[0].available = 2;
console.log(original[0].available); // 2: element still shared.
~~~

**slice**, array spread, and object spread are **shallow copies**. They copy outer structure, **never automatically cloning nested objects**. If elements are mutable, shallow cloning does not keep old snapshots immutable.

### 2.3. Deep Copy: Isolating Nested Data, Potentially High Cost

For an N-element structure, copying every element and sub-structure usually takes time/memory proportional to **total data copied**, not just root field counts.

A tool like **structuredClone** has applicability conditions depending on data types and runtimes; it does not replace designing invariants, business validation, or handling resources like sockets, class instances, and database handles. Never push domain objects through JSON stringify/parse to "deep clone": it alters representations of several types and fails to preserve all behaviors.

### 2.4. Structural Sharing: Changing Only What Changed

In a well-designed immutable model, **unchanged parts are shared** between old and new versions, provided they cannot be secretly mutated.

Example:

~~~typescript
const first = Object.freeze({ sku: "A", available: 5 });
const second = Object.freeze({ sku: "B", available: 8 });

const before = Object.freeze([first, second]);
const after = Object.freeze([
  Object.freeze({ sku: "A", available: 4 }),
  second
]);

console.log(before[0].available);    // 5
console.log(after[0].available);     // 4
console.log(before[1] === after[1]); // true: immutable element shared.
~~~

Here we still **allocate a new array**. Sharing unchanged elements saves cloning each object, **yet copying an N-element array still costs O(N)**. Never call this an "O(1) update" solely because structural sharing exists.

## 3. What You Need to Know About Performance Before Deciding

No single strategy is optimal for every case. Understand the **workload** profile:

| Question | Why Does It Matter? |
| --- | --- |
| Total element count N and size per element? | Determines clone cost and baseline memory. |
| Read/write ratio, updates per request? | Snapshots help heavy readers, while frequent copying can be costly. |
| How many versions must stay alive concurrently? | Long histories raise live retained memory even when sharing elements. |
| Access by index, key, or range? | Arrays, Maps, and persistent trees have different complexities. |
| Are there SLAs for throughput, p95, p99, or peak memory? | Optimizations must meet measured requirements, not guessed speed. |
| Are there side effects and multiple concurrent writers? | Immutable in-memory state never replaces transactions or version checks. |
| Is data deeply nested or containing Date, Map, Set, class instances? | Shallow copy/freeze may fail to protect inner state. |
| Does code run on a hot path or an admin job? | Copy cost matters mainly with sufficient frequency and size. |

### 3.1. Complexity: Comparing the Right Operations

With N stock lines and K updates on one state:

| Organization | Single Update by SKU | Extra Memory per Update | Notes |
| --- | --- | --- | --- |
| **Linear array scan then copy array** | O(N) lookup + O(N) copy | O(N) new array references | Unchanged elements can be shared if immutable. |
| **Deep clone all N objects** | O(N) or higher by nested structure | O(entire cloned graph size) | Usually more expensive when only one line changes. |
| **Private mutable Map, lookup by SKU** | O(1) average lookup/update | O(1) average per change | Assumes hash map under typical conditions; does not stop DB races. |
| **Copy entire Map then update** | O(N) to copy Map | O(N) | ReadonlyMap does not turn Map into a persistent map. |
| **Persistent map/tree with structural sharing** | Often O(log N) for balanced trees | O(log N) new nodes | Varies by structure and library; do not assume all implementations match. |
| **Batch K changes, copy array once** | O(N + K) with a suitable SKU index | O(N + K) temporary | Differs from K copies at O(KN); must handle validation and atomicity. |

**O(...)** notation describes scaling trends as size grows, without measuring constants like object overhead, locality, CPU cache, GC, and JavaScript engine optimizations. A better Big-O algorithm is not always faster for small N.

### 3.2. Distinguishing Copied Data Volume from Retained Live Data

Suppose changing one line creates a new N-element array reusing N−1 immutable objects.

- If only **the latest version is kept**, old arrays can be reclaimed by GC once unreferenced.
- If **K historical versions** are retained, you may keep K arrays holding N references: array memory trends toward **O(KN)** even when line objects are shared.
- With a properly designed persistent structure, updates generally allocate only nodes along the modified path, making many live versions more economical.
- With **deep copying** per version, copies of every element and nested data are also created.

That explains why two "immutable" implementations can have vastly different performance profiles.

## 4. Practical Case: Multi-SKU Inventory

Business assumptions:

- Each SKU appears once in the inventory set.
- **available** is a non-negative safe integer.
- **reserve(sku, quantity)** requires quantity to be a positive safe integer.
- Deduct only when available suffices.
- Each successful reservation increments **version** by one; failed operations leave state unchanged.
- Prior versions must stay **unchanged** if used as historical snapshots.

These constraints are assumptions for this lesson. In real retail systems, "available" can depend on warehouses, batches, hold expirations, audits, and order-confirmation timing. Those require explicit policies and storage-layer consistency checks, not merely an in-memory array.

### 4.1. Types Representing a Snapshot

~~~typescript
type StockLine = Readonly<{
  sku: string;
  available: number;
}>;

type InventorySnapshot = Readonly<{
  version: number;
  lines: ReadonlyArray<StockLine>;
}>;
~~~

**Readonly** blocks normal assignments during TypeScript checks, without freezing objects at runtime. Use a factory to validate and copy incoming data.

~~~typescript
function createInventorySnapshot(
  inputLines: ReadonlyArray<StockLine>
): InventorySnapshot {
  const seen = new Set<string>();

  const lines = inputLines.map(line => {
    if (typeof line.sku !== "string" ||
        line.sku.trim() === "") {
      throw new Error("INVALID_SKU");
    }

    if (seen.has(line.sku)) {
      throw new Error("DUPLICATE_SKU");
    }
    seen.add(line.sku);

    if (!Number.isSafeInteger(line.available) ||
        line.available < 0) {
      throw new RangeError("INVALID_AVAILABLE");
    }

    return Object.freeze({
      sku: line.sku,
      available: line.available
    });
  });

  return Object.freeze({
    version: 0,
    lines: Object.freeze(lines)
  });
}
~~~

In this structure, each StockLine contains only **string/number**. The factory copies every line and freezes each line, the array, and the root, preventing any shared mutable StockLine from callers.

**Limitation:** if data comes from **JSON/unknown**, an adapter must validate object/array shapes before calling the factory. TypeScript parameter types do not check nulls or malformed JavaScript inputs at runtime. The factory above only handles immutability once inputs have valid shape.

## 5. Option A: Immutable Snapshots, Copying Array on Update

We write a pure function taking a snapshot and returning a new snapshot without mutating old state.

~~~typescript
function reserveImmutable(
  snapshot: InventorySnapshot,
  sku: string,
  quantity: number
): InventorySnapshot {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new RangeError("INVALID_QUANTITY");
  }

  const index = snapshot.lines.findIndex(
    line => line.sku === sku
  );
  if (index < 0) {
    throw new Error("SKU_NOT_FOUND");
  }

  const current = snapshot.lines[index];
  if (current.available < quantity) {
    throw new Error("INSUFFICIENT_STOCK");
  }

  const nextVersion = snapshot.version + 1;
  if (!Number.isSafeInteger(nextVersion)) {
    throw new RangeError("VERSION_OVERFLOW");
  }

  const nextLines = snapshot.lines.slice();
  nextLines[index] = Object.freeze({
    sku: current.sku,
    available: current.available - quantity
  });

  return Object.freeze({
    version: nextVersion,
    lines: Object.freeze(nextLines)
  });
}
~~~

On each update, the function:

1. Checks quantity and stock sufficiency.
2. Locates the SKU line via **findIndex: O(N)**.
3. Copies the reference array via **slice: O(N)**.
4. Creates **one new StockLine**, keeping other StockLines via immutable sharing.
5. Returns a snapshot with a new version; leaves old snapshot untouched.

**Total complexity in N is O(N)**. Calling this function K times consecutively on a large cart can take time proportional to **O(KN)**. Retaining every old snapshot also increases memory for K arrays.

### 5.1. Benefits of Option A

- **Before–after snapshots easy to compare:** enables logging versions, replaying, or testing each change.
- **Readers suffer no hidden mutations:** callers holding older snapshots still observe older counts.
- **Clear side effects:** reserveImmutable only computes results; persistence or events stay outside.
- **Easy to test invariants:** valid inputs guarantee valid sums and accurate SKU updates in outputs.

### 5.2. Trade-Offs

- Array copy and linear scan on **every** reservation.
- If callers retain many historical versions, live array backing storage grows.
- GC must collect many short-lived arrays and objects; real frequency and cost depend on runtime.
- In systems modifying multiple SKUs per request, repeated calls create unnecessary intermediate versions.

This option remains very reasonable for small datasets, infrequent updates, undo/snapshot needs, or auditability. Never claim it always performs poorly; measure against real workloads.

## 6. Option B: Encapsulated Mutation Inside One Owner

If an application maintains a working stock store **without needing a snapshot after every operation**, mutable data can stay inside an accountable object. Callers never receive the internal Map directly.

~~~typescript
class MutableInventoryStore {
  private readonly bySku = new Map<string, number>();
  private version = 0;

  constructor(lines: ReadonlyArray<StockLine>) {
    const validated = createInventorySnapshot(lines);

    for (const line of validated.lines) {
      this.bySku.set(line.sku, line.available);
    }
  }

  reserve(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new RangeError("INVALID_QUANTITY");
    }

    const current = this.bySku.get(sku);
    if (current === undefined) {
      throw new Error("SKU_NOT_FOUND");
    }

    if (current < quantity) {
      throw new Error("INSUFFICIENT_STOCK");
    }

    if (!Number.isSafeInteger(this.version + 1)) {
      throw new RangeError("VERSION_OVERFLOW");
    }

    // Mutate only after all conditions in the example pass.
    this.bySku.set(sku, current - quantity);
    this.version += 1;
  }

  availableFor(sku: string): number | undefined {
    return this.bySku.get(sku);
  }

  snapshot(): InventorySnapshot {
    const lines = Array.from(
      this.bySku,
      ([sku, available]) =>
        Object.freeze({ sku, available })
    );

    return Object.freeze({
      version: this.version,
      lines: Object.freeze(lines)
    });
  }
}
~~~

Key point: **the mutable Map is never exposed through the API**. Updates go through `reserve`, validating quantity, SKU, stock sufficiency, and version. Returned snapshots construct fresh frozen objects.

### 6.1. When Does This Pay Off?

- **Lookup/update by SKU:** Map offers near **O(1)** expected cost under normal conditions; no scanning and copying all N lines per update.
- **No per-write history needed:** if snapshots are exported only occasionally, O(N) cost occurs only when a copy is requested.
- **Clear data lifecycle:** one component holds write authority, while callers only query or issue validated commands.

Example:

~~~typescript
const store = new MutableInventoryStore([
  { sku: "BOOK-1", available: 10 },
  { sku: "PEN-1", available: 20 }
]);

const before = store.snapshot();
store.reserve("BOOK-1", 3);
const after = store.snapshot();

console.log(before.lines[0].available); // 10
console.log(after.lines[0].available);  // 7
console.log(store.availableFor("BOOK-1")); // 7
~~~

The **before** snapshot remains unchanged because `snapshot()` builds fresh copies without exposing the inner Map.

### 6.2. What This Approach Does Not Solve Alone

- **MutableInventoryStore** remains mutable state. Tasks reading it at different times can see different values.
- If a public method exposes the Map or returns internal mutable objects, encapsulation breaks.
- If two processes or two independent instances update the same stock in a database, per-instance validation **is not enough to prevent overselling**.
- If methods introduce **await** steps between read and write, re-examine consistency under interleaved access.
- Controlling mutation in memory **never replaces transactions, conditional updates, or versioning** at durable storage layers.

**Lesson:** controlled mutation can be a solid maintainability and performance solution. The smell lies in **mutation without clear owners, invariants, and contracts**.

## 7. Option C: Immutable but Batching Multiple Updates into One Copy

Suppose a reservation request contains K line items on the same snapshot. Calling reserveImmutable K times copies the N-element array **K times**. If the entire request must succeed or fail as a unit, we can **use a local working array and emit a single snapshot**.

~~~typescript
type StockReservation = Readonly<{
  sku: string;
  quantity: number;
}>;

function reserveBatch(
  snapshot: InventorySnapshot,
  requests: ReadonlyArray<StockReservation>
): InventorySnapshot {
  if (requests.length === 0) {
    return snapshot;
  }

  const indexes = new Map<string, number>();

  snapshot.lines.forEach((line, index) => {
    indexes.set(line.sku, index);
  });

  // Copy array only once.
  const nextLines = snapshot.lines.slice();

  for (const request of requests) {
    if (!Number.isSafeInteger(request.quantity) ||
        request.quantity <= 0) {
      throw new RangeError("INVALID_QUANTITY");
    }

    const index = indexes.get(request.sku);
    if (index === undefined) {
      throw new Error("SKU_NOT_FOUND");
    }

    const current = nextLines[index];
    if (current.available < request.quantity) {
      throw new Error("INSUFFICIENT_STOCK");
    }

    nextLines[index] = Object.freeze({
      sku: current.sku,
      available: current.available - request.quantity
    });
  }

  const version = snapshot.version + 1;
  if (!Number.isSafeInteger(version)) {
    throw new RangeError("VERSION_OVERFLOW");
  }

  return Object.freeze({
    version,
    lines: Object.freeze(nextLines)
  });
}
~~~

**Significance of the example:**

- SKU index is built **once in O(N)**.
- Array is copied **once in O(N)**.
- K requests perform Map lookups in expected **O(1)** each.
- Overall trend is **O(N + K)** instead of O(KN) from K array copies.
- If the same SKU appears multiple times in requests, subsequent lines use the decremented value in **nextLines**, not the stale snapshot value.
- If any request fails, the function throws before returning. **Old snapshot stays untouched**, and the local working array never escapes.

Note: this provides **pure-function atomicity at the return-value level**, not a database transaction. If callers perform I/O between updates or multiple processes commit new versions concurrently, external consistency control is still needed.

### 7.1. What Batching Helps With and What It Trades Off

Grouping K changes into one batch reduces copies, yet creates a coarser **success/failure unit**. That fits when a user places a multi-line order handled together. It does not fit when contracts require **each line to be an independent transaction**, allowing partial successes and failures.

If business requirements demand per-line outcomes, design explicit **partial success**, processing order, and rollbacks; never batch solely for speed.

## 8. Deeper Structural Sharing: Avoiding Copying N Elements Every Time

In `reserveImmutable`, unchanged **StockLine objects** are shared, yet the array container is copied completely. For large datasets, consider structures supporting **path-based structural sharing**:

~~~text
Before update:                          After update:
          Root A                              Root B
        /        \                          /        \
   Branch 1   Branch 2                 Branch 1    Branch 2'
      / \        / \                     / \          / \
     ...        ...                      ...         ...
                ↑                        ↑
      unchanged branches are shared between both versions
~~~

In a balanced tree or persistent map, updating one element generally allocates nodes along the path from root to that element, while unchanged branches are shared. Cost can stay around **O(log N)** instead of copying all N references.

### 8.1. Not All "Structural Sharing" Is Alike

- **Copy array + share elements:** O(N) for the container.
- **Persistent tree/map sharing nodes:** typically updates proportional to tree height; implementation-dependent.
- **Copy-on-write:** clones only when separating shared data; effectiveness depends on boundaries and write ratio.
- **Specialized immutable collections:** may optimize batches or transient edits (`withMutations`) per library API.
- **TypeScript `ReadonlyMap`:** only restricts mutating methods on that typed reference; **not a persistent map** and provides no safety when mutable aliases remain.

Do not switch to persistent data-structure libraries purely for theoretical O(log N). Libraries bring dependency cost, bundle size, per-node memory overhead, serialization friction, and maintenance skill requirements. Weigh them against workload, size, and product needs.

## 9. Read-Heavy, Write-Heavy, or History-Heavy? Three Distinct Needs

### 9.1. Read-Heavy, Write-Rare Workloads

A fee table loaded once and read continuously fits **immutable snapshots**. Copying on rare updates is negligible; readers never worry about silent mutations.

**Examples:** active pricing schedule snapshots, approved config versions, data broadcast to multiple reader workers.

### 9.2. Write-Heavy, Snapshot-Rare Workloads

A frequently updated counter, buffer, or working stock table can suit **encapsulated mutation** that exports snapshots only when needed. Control aliases, validation, transactions, and consistency.

**Examples:** intermediate optimization algorithm state, in-process event counters, component-managed caches.

### 9.3. Needing Multiple Concurrent Versions

An editor with undo/redo or an audit system reproducing past states strongly benefits from **immutable versions**. When version counts grow large, copying everything on every edit puts heavy pressure on memory. Then structural sharing, event logs with periodic snapshots, or alternative models merit consideration.

**Examples:** document edit history, configuration revisions, replaying state from events.

### 9.4. Initial Selection Matrix

| Primary Need | Worthwhile Starting Point | What Must Be Verified |
| --- | --- | --- |
| Small state, clarity, keep old versions. | Immutable records + controlled copies. | Copy speed and risk of nested aliases. |
| Large state, frequent updates, no per-step history needed. | Encapsulated mutation behind validated API. | No leaked state, transaction/concurrency, invariant tests. |
| Large state, retain many versions. | Persistent data structures or snapshots + event log. | Memory retention, serialization, keyed lookup, latency. |
| One request makes multiple related updates. | Batch + emit single final snapshot. | Business atomicity, error precedence, partial success. |
| Integration boundary with untrusted data. | Parse/validate then construct valid state. | Runtime types, schemas, errors, units, and contracts. |
| Hot path with strict memory limits. | Benchmark options and optimize data structures. | p95/p99, GC, allocations, real workload. |

This matrix is only an **initial hypothesis**. Measure before claiming any option outperforms another in your actual runtime and system.

## 10. What Does a Trustworthy Performance Measurement Require?

Performance is not a single timing run on a developer laptop. Especially in JavaScript/TypeScript, results vary with **JIT warm-up, GC, object shapes, heap size, OS, CPU, deployment platform, and allocation rates**.

### 10.1. Choose a Representative Workload

Before benchmarking, write down:

- **N:** SKU counts at small, medium, and large product scales.
- **K:** updates per request and requests per second.
- **Access distribution:** random SKUs or skewed toward a hot subset?
- **Read/write ratio:** e.g., far more stock reads than updates, or vice versa.
- **Retention:** are old versions kept, for how long, and how many?
- **Record size:** strings/numbers only or deeply nested objects?
- **Execution environment:** Node/browser, heap limits, concurrency, storage mechanisms.
- **SLOs:** p95/p99 thresholds, throughput, peak memory, and acceptable bounds.

Example numbers in an experiment plan **are not benchmark results** and must never be presented as real measurements.

### 10.2. Illustrative Benchmark Scenario

~~~text
Across representative product sizes N:
  1. Build datasets with identical values, verify validity.
  2. Warm up identically for each candidate.
  3. Run the exact same sequence of valid reads and reservations.
  4. Compare:
      A. reserveImmutable (copy array every update)
      B. MutableInventoryStore.reserve (in-class mutation)
      C. reserveBatch (batch K updates into one snapshot)
      D. Persistent map (if genuinely needed)
  5. Record:
      throughput, p50, p95, p99 latency,
      memory allocations, peak heap, GC pauses,
      CPU, and live snapshot count.
  6. Repeat across independent runs, cross-check business outputs.
~~~

Always **compare identical behavior**. If A produces a snapshot after every write while B never produces snapshots, B naturally does less work. For a fair comparison, use a scenario requiring **the same snapshot count** or explicitly note you are comparing two different contracts.

Also separate **state-creation cost** from **serialization/DB/network cost**. If most latency stems from database queries, shaving microseconds off array cloning (if any) may not noticeably improve user latency.

### 10.3. Track Distributions, Not Averages Alone

**Mean latency** can hide slow tail requests caused by GC, large object clones, or contention. For services with SLOs, **p95/p99** and **tail latency** often matter most. Yet computing p99 from too few samples is unstable; gather enough samples and document methodology.

Metrics to interpret in context:

| Metric | Helps Answer |
| --- | --- |
| **Throughput** | How many ops/requests can the system handle under load? |
| **p50/p95/p99** | How slow are typical and tail requests? |
| **Allocation rate** | How much garbage-collectible data does each op allocate? |
| **Heap peak / live heap** | How much memory is required, especially holding many snapshots? |
| **GC frequency/pause** | How much does garbage collection impact response times? |
| **CPU time** | How much compute goes to copying/validation? |
| **Correctness counters** | Are there invariant errors, lost updates, or corrupted data? |

### 10.4. Common Microbenchmark Pitfalls

1. Running too few iterations, letting **JIT warm-up** skew numbers.
2. Leaving computed results unused, letting dead-code elimination optimize work away.
3. Allocating setup data inside one strategy's timed region but outside another's.
4. Benchmarking B on warm-cached data while A pays cold-start costs.
5. Testing only a tiny N and extrapolating linearly to 1000x larger data.
6. Ignoring memory retention, missing live retained snapshots.
7. Comparing two approaches **with different contracts**: one snapshots, one mutates in memory only.
8. Drawing firm conclusions from p99 on a handful of samples.

Never set a universal "acceptable latency threshold" across projects. **Your own system's SLOs and profiles** are the deciding standard.

## 11. Data Invariants and Correctness Come Before Optimization

Picking a faster update structure that leaks mutable state or corrupts stock counts is not an improvement. Before measuring, every candidate must satisfy **the same contract**.

### 11.1. Value and Behavior Test Matrix

| Case | Expected Result | Protected Risk |
| --- | --- | --- |
| Create state with duplicate SKUs. | Reject **DUPLICATE_SKU**. | Prevents duplicate keys in illustrative model. |
| Negative or non-integer available. | Reject **INVALID_AVAILABLE**. | Prevents invalid stock. |
| Reserve quantity 0, negative, or 1.5. | Reject **INVALID_QUANTITY**. | Requested quantity invariant. |
| Reserve missing SKU. | Reject **SKU_NOT_FOUND**. | Never auto-create stock lines. |
| Reserve exceeding available. | Reject **INSUFFICIENT_STOCK**. | Prevents negative quantities. |
| Valid reservation. | available decreases accurately, version increments by one. | Correct domain decision. |
| Failed operation. | State and version stay unchanged. | Avoids partial updates. |
| Old snapshot immutable after update. | Old snapshot retains old values. | Protects historical reads. |
| Batch multiple requests for same SKU. | Deducts sequentially in order and blocks on shortage. | Never reuses stale values. |
| Batch with one invalid request. | Returns no new snapshot; input untouched. | Pure-function integrity. |
| Version hits safe integer limit. | Reject **VERSION_OVERFLOW**. | Prevents losing version precision. |

In real systems, specify error precedence when both **invalid quantity** and **missing SKU** happen together; the examples check quantity first. Never silently reorder error checks during refactoring if callers depend on that contract.

### 11.2. Before-and-After Immutable Snapshot Tests

~~~typescript
describe("immutable inventory snapshots", () => {
  it("does not mutate the original snapshot", () => {
    const before = createInventorySnapshot([
      { sku: "BOOK-1", available: 10 },
      { sku: "PEN-1", available: 20 }
    ]);

    const after = reserveImmutable(
      before,
      "BOOK-1",
      3
    );

    expect(before.version).toBe(0);
    expect(after.version).toBe(1);
    expect(before.lines[0].available).toBe(10);
    expect(after.lines[0].available).toBe(7);

    // Unchanged element is safely shared.
    expect(before.lines[1]).toBe(after.lines[1]);
  });

  it("rejects insufficient stock without changing input", () => {
    const before = createInventorySnapshot([
      { sku: "BOOK-1", available: 2 }
    ]);

    expect(() =>
      reserveImmutable(before, "BOOK-1", 3)
    ).toThrow("INSUFFICIENT_STOCK");

    expect(before.lines[0].available).toBe(2);
    expect(before.version).toBe(0);
  });
});
~~~

This uses Jest/Vitest syntax. The essential test is **old snapshot stays unchanged**. Checking same-reference identity on unchanged elements is specific to structural-sharing implementations, not a requirement of every immutable model.

### 11.3. Encapsulated Mutation Tests

~~~typescript
describe("controlled mutable inventory", () => {
  it("updates through a guarded method", () => {
    const store = new MutableInventoryStore([
      { sku: "BOOK-1", available: 10 }
    ]);

    const before = store.snapshot();
    store.reserve("BOOK-1", 3);
    const after = store.snapshot();

    expect(store.availableFor("BOOK-1")).toBe(7);
    expect(before.lines[0].available).toBe(10);
    expect(after.lines[0].available).toBe(7);
    expect(after.version).toBe(before.version + 1);
  });

  it("does not update state after rejection", () => {
    const store = new MutableInventoryStore([
      { sku: "BOOK-1", available: 2 }
    ]);

    const before = store.snapshot();

    expect(() => store.reserve("BOOK-1", 3))
      .toThrow("INSUFFICIENT_STOCK");

    expect(store.snapshot()).toEqual(before);
  });
});
~~~

An owned mutable design can still pass **the same contract tests as an immutable model**. Implementation differences do not have to produce observable behavioral differences.

### 11.4. Batch Test With a Mid-Batch Failure

~~~typescript
it("does not publish partial batch results", () => {
  const before = createInventorySnapshot([
    { sku: "BOOK-1", available: 10 },
    { sku: "PEN-1", available: 1 }
  ]);

  expect(() => reserveBatch(before, [
    { sku: "BOOK-1", quantity: 3 },
    { sku: "PEN-1", quantity: 2 }
  ])).toThrow("INSUFFICIENT_STOCK");

  expect(before.lines[0].available).toBe(10);
  expect(before.lines[1].available).toBe(1);
  expect(before.version).toBe(0);
});
~~~

This proves **the pure function never publishes partial updates**. It **does not prove** a multi-row database write has a transaction or prevents overselling under concurrent requests.

## 12. With Multiple Writers: Immutability Does Not Replace Concurrency Control

Suppose the database stores stock BOOK-1 = 10. Two requests both read 10; one reserves 7 items and the other reserves 5. If both build new snapshots and overwrite without checking version, final state may reflect only one reservation. That is a **lost update**, not a bug Readonly or Object.freeze can stop.

### 12.1. Conditional Update at the Storage Layer

A common approach ensures the update succeeds only when sufficient stock remains:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

After the statement, the application must check **actual updated row count**, handle failure, and ensure quantity was validated as a positive integer. This only illustrates the business condition; syntax and transaction mechanisms depend on the DB used.

If the operation must also write reservations, audits, or events, transactions or another synchronization model may be required so obligations move together. Never conclude a single SQL statement solves an entire multi-table business workflow.

### 12.2. Optimistic Concurrency With Versioning

Another approach sends the read state's **version** and writes only if version still matches expected:

~~~sql
UPDATE inventory_snapshots
SET payload = :newPayload,
    version = version + 1
WHERE inventory_id = :inventoryId
  AND version = :expectedVersion;
~~~

If zero rows update, handle conflict per policy: reload, recompute, and retry with limits, or return conflict to the caller. Never retry infinitely; with non-idempotent side effects, design separately.

### 12.3. Three Distinct Kinds of Safety

| Safety Kind | Typical Mechanism | What Does It Not Guarantee? |
| --- | --- | --- |
| **Do not mutate old snapshots** | Immutable values + copies/structural sharing. | Does not stop database lost updates. |
| **Do not let callers mutate internal state** | Encapsulation + validated methods. | Does not stop multiple instances writing concurrently. |
| **Consistency across writers** | Conditional updates, versioning, suitable transactions/locks. | Does not replace data validation and business contracts. |

A good design can combine all three: local mutable cache for speed, immutable snapshots for communication, and transactions/versions at the authoritative store.

## 13. Not Every Task Needs State Copying

### 13.1. Local Mutation Inside Pure Algorithms

A function can use a **mutable array as a private workspace**, never let it escape, and return a finished result. From the caller's perspective, the function remains **pure** if identical inputs yield identical outputs without mutating any external state.

~~~typescript
function sortedSkuList(
  input: ReadonlyArray<string>
): ReadonlyArray<string> {
  const working = [...input];
  working.sort();

  return Object.freeze(working);
}
~~~

**working.sort()** is a mutation, yet only touches the newly allocated array owned by the function. **input** stays intact, and output is a new array. This is a common balance: use mutation **within local boundaries** for efficiency while keeping immutable contracts **at the function boundary**.

Here elements are primitive strings. If elements were mutable objects, copying only the array would not isolate mutations to those objects.

### 13.2. Buffers, Streaming, and Large Arrays

For event streams, images, numeric data, or network buffers, copying every chunk on every operation causes heavy allocation. Buffers managed with explicit ownership, bounded pools, and read-only APIs may fit better.

However, if a buffer is handed to a consumer while the producer still writes to the same memory, silent data corruption can happen. Define **ownership transfer**, copy at boundaries, or synchronize when real sharing exists.

### 13.3. Managed Caches

Caches are naturally mutable: keys are added, entries expire, hit/miss stats change. You do not have to force caches into persistent data structures. What matters is that caches **do not become the sole unguarded source of truth for a business invariant** and never let callers corrupt cached entries through leaked references.

## 14. Pitfalls When Switching to Immutable Data

### 14.1. Deep-Cloning Everything on Every Operation

If a request changes one line while code deep-clones hundreds of thousands of lines, costs can be disproportionate. Look at path-based copying, structural sharing, batching, or controlled internal mutation.

### 14.2. Using Spread and Assuming Everything Is Immutable

~~~typescript
const next = { ...previous };
// If previous.items is a mutable array, next.items still shares it.
~~~

Spread clones only the outer layer. Understand the reference graph, which sub-structures may be shared, and how to block writes from old aliases.

### 14.3. Freezing a Map and Thinking It Cannot Change

**Object.freeze(map)** does not turn Map's internal storage into an immutable collection. **ReadonlyMap** is also just a static type restriction on that reference. To protect snapshots, convert Maps into copied read-only structures or use genuine persistent maps.

### 14.4. Optimizing One Helper While Ignoring Batch Costs

One O(N) copy may be fine for one update, yet K sequential calls create O(KN) work. Evaluate **request units** and batching before concluding from a single call.

### 14.5. Assuming Mutable Is Faster in Every Case

Mutation avoids copies, yet if you then need locks, synchronization, frequent defensive snapshots, dirty tracking, and alias-bug fixes, system-wide cost can end up higher. Measuring one update function does not reflect total cost.

### 14.6. Assuming Immutability Solves Concurrency

Two writers creating valid snapshots from the same version and overwriting each other still cause lost updates. Conditional writes and version management at durable storage remain necessary.

### 14.7. Rewriting the Whole Data Model Immediately Upon Seeing a Smell

A system-wide rewrite can alter serialization, public signatures, error ordering, cache behavior, identity, and update contracts. **Narrow the scope** to verified risks and measure step by step.

### 14.8. Benchmarking Without Checking Correctness

An approach that is faster because it skips validation or omits snapshots required by callers **is not a valid optimization**. Verify outputs, invariants, and contracts before comparing timings.

## 15. Considering Links to Other Code Smells

| Code Smell | When It Relates to Mutable/Immutable Decisions |
| --- | --- |
| **Large Class** | A mutable store handling validation, pricing, persistence, and events may have too many reasons to change. |
| **Long Method** | An update function cloning structures, checking stock, querying DB, and sending email gets hard to follow. |
| **Duplicate Code** | Multiple callers copy and update state with separate rules, risking invariant drift. |
| **Feature Envy** | An external helper repeatedly edits fields the data owner should control; though adapters can validly read snapshots to map. |
| **Shotgun Surgery** | Changing state structure forces edits everywhere because everyone depends directly on mutable arrays. |
| **Data Class** | An object exposing only fields and public setters pushes business decisions outside. |
| **Primitive Obsession** | available, quantity, and version are raw numbers; dedicated validation or types may help if unit/role bugs appear. |

Never make an immutable structure overly complex just to fix one symptom while creating new problems: multi-layered APIs, huge copies, or scattered policies. Focus on **data ownership and real cost of change**.

## 16. Step-by-Step Decision and Refactoring Process

### Step 1 — Document the Current Bug/Risk

E.g., caller A holds a reference to sharedStock while caller B mutates the same array, altering quantities in an older report. Record a reproducible scenario and matching test. Do not stop at "the code has many assignments".

### Step 2 — Identify Boundaries Needing Protection

Ask which components mutate state, which only read, whether snapshots must keep history, and where source-of-truth data lives. Check serialization paths and side effects.

### Step 3 — Document Contracts Before Changing Code

Define unique SKUs, non-negative available, positive reserve quantity, out-of-stock errors, versioning, and snapshot read semantics. Write tests for boundary values and key input paths.

### Step 4 — Measure Workload and Set Performance Criteria

Gather N, K, read/write ratio, record size, live version count, p95/p99, throughput, and memory budget. Without data, do not guess that deep cloning is certainly fast enough or that mutation is certainly mandatory.

### Step 5 — Try the Smallest Option Fixing the Risk

If the bug is solely a shared array, **copy at the boundary** or hide writes inside an owner. If history is needed, try immutable snapshots with structural sharing. If K updates arrive per request, try batching. Do not change every module unnecessarily.

### Step 6 — Preserve Behavior and Verify Concurrency

Run tests for invariants, invalid inputs, stale versions, events/audits, and storage contracts. With multiple writers, verify conditional updates/versioning or transactions. Never use performance as an excuse to drop validation.

### Step 7 — Benchmark on Equivalent Scenarios

Measure latency, throughput, GC, allocations, and peak memory. Compare candidates doing the same work; report measurement limits and variance.

### Step 8 — Decide to Keep, Simplify, or Optimize Deeper

If shallow copy with immutable elements meets SLOs, skip complex persistent libraries. If updates are heavy and cloning is a genuine bottleneck, consider batching, persistent maps, or encapsulated mutation. If the main risk is DB lost updates, fix concurrency at the storage layer rather than only changing the object model.

### Step 9 — Migrate Callers and Observe Post-Deployment

After changing models, monitor data flowing through APIs/workers/repositories, error rates, throughput, p95/p99, and heap. Keep compatibility wrappers if needed, then retire old paths on schedule. Never declare victory solely from helper unit tests passing.

## 17. Self-Assessment Exercises

### Exercise A — Is Shallow Copy Safe Yet?

~~~typescript
const original = [{ sku: "A", available: 5 }];
const copied = [...original];

copied[0].available = 1;
~~~

**Question:** Is `original` still 5? Why?

**Analysis:** No. The array was copied, yet the element object remains shared. Copy modified elements or only share elements guaranteed immutable.

### Exercise B — One Million Elements, One Hundred Updates

An array structure has very large N; each update calls **slice** and replaces one element. One request applies K changes to the same state.

**Question:** What is the cost trend, and how should optimization be approached?

**Analysis:** Each update is O(N), K updates around O(KN). You can batch into one copy, use suitable indexing, persistent collections, or encapsulated mutation; while preserving version and error-handling contracts.

### Exercise C — Single Instance and Single Writer

An internal cache uses a private Map; only one component writes through a validated API, storing no history. A reviewer demands switching to a persistent map upon spotting **set**.

**Question:** Is there sufficient evidence of a smell?

**Analysis:** Insufficient evidence. Encapsulated mutation can be reasonable. Check aliases, concurrency, and snapshot frequency, and measure bottlenecks before changing.

### Exercise D — Many Historical Versions

An editor must retain 500 live versions simultaneously. On every element edit, code clones an entire N-reference array and keeps them all.

**Question:** How should this be analyzed?

**Analysis:** Live retained arrays can grow as O(KN). Consider persistent data structures, sparse snapshots + change logs, or appropriate history compaction, measuring lookup and restoration costs.

### Exercise E — Does `ReadonlyMap` Protect at Runtime?

A module exposes **ReadonlyMap<string, number>** while another place keeps a mutable reference to the same Map.

**Question:** Is it protected at runtime?

**Analysis:** No. `ReadonlyMap` restricts write methods on that typed reference in TypeScript, without stopping mutable aliases from altering the Map. For snapshots, copy or use genuinely immutable structures.

### Exercise F — Two Requests Reserving Stock Concurrently

Both requests read available = 10; request A reserves 7, B reserves 5. Each builds an immutable snapshot and overwrites the database without version checks.

**Question:** Are lost updates prevented?

**Analysis:** Lost updates/overselling still happen. Use conditional updates, versioning, or suitable transactions. Immutability protects old snapshots, not cross-writer consistency.

### Exercise G — A Benchmark Concludes Mutation Is Faster

A benchmark compares `reserveImmutable` (always building a snapshot) with `MutableInventoryStore.reserve` (never calling snapshot), reporting option B is much faster.

**Question:** Is this a fair comparison?

**Analysis:** Those are two different workloads. If every operation requires emitting a snapshot, include snapshot cost in B. If only an end-of-batch snapshot is needed, benchmark that scenario for both and state the contract clearly.

### Exercise H — One Failure After Three Valid Lines

A request has four lines; the last lacks stock. An immutable batch model uses a working array and returns a snapshot only when all four pass.

**Question:** What does this guarantee and what does it not?

**Analysis:** The input snapshot stays unchanged; that is a pure-function guarantee. Yet if DB writes or events occurred per line, function purity alone cannot guarantee rollback. Transactions or matching compensation are still required.

### Exercise I — Switching to Deep Clone Keeps Tests Green

A workflow previously preserved an object's reference identity across two steps, and now deep-clones before calling the second service. Business tests check only quantities and stay green.

**Question:** What might be missed?

**Analysis:** Verify contracts around identity, event listeners, special objects, and references. Deep cloning can alter reference relationships or object behavior depending on the clone method. Tests must guard actual contracts, not just one numeric field.

## 18. Checklist Before Approving a Data-Model Change

- **Risk:** Have aliasing bugs, scattered mutations, or broken invariants been reproduced?
- **Ownership:** Who can write and who only reads? Do mutable references escape outside?
- **Contract:** Are immutable snapshots needed after every operation or only at request end?
- **Scale:** What are N and K in real workloads?
- **History:** How many versions stay alive concurrently, and for how long?
- **Structure:** Is shallow copy enough with immutable elements, or are there modifiable nested objects?
- **Cost:** Have copying, allocations, GC, p95/p99, and peak memory been measured?
- **Options:** Can batching, persistent structures, or hidden mutation replace full deep clones?
- **Concurrency:** Does storage have versioning/transactions/conditional updates when multiple writers exist?
- **Correctness:** Are input validation, errors, ordering, audits, and non-partial outputs tested?
- **Compatibility:** Are APIs, serialization, identity, and legacy callers affected?
- **Payoff:** After refactoring, is code easier to understand, harder to break invariants, and within SLOs?

A solid technical proposal states clearly:

> **Problem:** the stock array is shared and callers can mutate quantities bypassing validation.  
> **Requirements:** non-negative, positive integer quantity, heavy reads, frequent updates, snapshots needed before report export without per-write history.  
> **Candidates:** owner managing a private mutable Map; guarded public `reserve` API; snapshot copies and freezes on export. Compared against per-write immutable snapshots and per-request batching.  
> **Verification:** invariant tests, unchanged snapshots, error cases, DB concurrency, and representative-workload benchmarks for p95/p99, allocations, and heap.  
> **Criteria:** eliminate uncontrolled aliases, preserve business outputs, stay within performance/memory limits.

If measurements show simple copying already meets requirements, pick the less complex solution. **Do not prematurely optimize with a new data-structure framework merely because it might be theoretically faster.**

## Conclusion

**Mutable Data** warrants fixing when state is shared and mutated without control, making invariants, snapshots, ownership, and behavior hard to predict. Moving everything to immutable data can improve reasoning and testability, yet implementation details matter: **full deep clones**, **shallow copies with immutable elements**, **batching**, **persistent structural sharing**, and **encapsulated mutation** carry very different costs.

Before changing models, confirm the risk to solve, data scope, read/write rates, retained version counts, and SLOs. Write tests guarding semantics and write-contention paths, then measure CPU, memory, GC, and latency on representative workloads. A **mutable store with clear write authority and safe snapshots** sometimes outperforms long chains of clones; conversely, **immutable versions** can be the right choice when history, state comparisons, and many readers are needed.

**The goal of refactoring is not eliminating every assignment or minimizing a microbenchmark, but controlling data changes at a cost fitting real requirements while verifiably upholding business invariants and contracts.**
