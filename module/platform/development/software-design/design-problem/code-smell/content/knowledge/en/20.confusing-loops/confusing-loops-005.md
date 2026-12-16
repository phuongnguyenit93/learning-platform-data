# Keeping Explicit Loops When Control Flow or Performance Matters

> **Chapter:** Confusing Loops  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery; verifying with context, tests, and metrics to choose appropriate refactorings rather than making mechanical changes.

Not every `for`, `while`, or `for await...of` loop is a code smell. Sometimes a long loop with many counters and nested conditions genuinely obscures intent. Yet there are also cases where **an explicit loop is the clearest expression**: needing `break` once enough results are gathered, `continue` to skip a record, `return` on finding a value, executing side effects sequentially, closing resources on early exit, or avoiding large intermediate arrays.

Seeing a loop and immediately rewriting it with `map`, `filter`, and `reduce` to look more “functional” can **lose early stopping, alter async ordering, do extra work, or hide error rules**. Conversely, keeping a `while` loop with multiple stop flags, multiple indices, and state updates scattered across branches is not a good choice either just because it is fast.

This lesson guides a precise design decision: **keep an explicit loop when control flow itself or performance constraints are part of the business/technical intent; simplify the loop's structure and test behavior rather than forcing a fixed style**.

After this lesson, you can:

- Distinguish a loop that is confusing due to **mixed responsibilities** from an explicit loop needed to control `break`, `continue`, `await`, retries, and resources.
- Define a loop's contract: input ordering, stopping conditions, results, number of records read, side effects, and exceptions.
- Decide when to use `map`, `filter`, `reduce`, `find`, `some`, iterators, or an explicit loop.
- Refactor a loop with multiple stop flags into a `for...of` loop with guard clauses and clear conditions **without losing early stopping**.
- Write tests verifying **whether records were read**, whether iterators are closed, and whether asynchronous flows preserve order.
- Evaluate runtime, memory, readability, and abstraction cost before concluding a refactor is beneficial.

## 1. “Confusing Loop” Does Not Mean “Contains the `for` Keyword”

**Confusing Loops** is a design signal when iteration makes it hard for readers to tell **what the loop is doing, when it stops, and which state is mutated**. Causes can include multiple responsibilities, scattered termination conditions, temporary variables updated across branches, or side effects mixed with computation.

Signs worth investigating:

| Sign | Question to Ask | Possible Improvement |
| --- | --- | --- |
| `while` using multiple flags `done`, `found`, `stop` | Which flag truly determines termination? | `break`, `return`, or guard clauses |
| Deeply nested `if` levels inside a loop | Can cases be skipped early? | `continue` with clear conditions |
| Loop validating, calling DB, writing events, and computing | Are responsibilities/side effects mixed? | Extract Function, clear transaction boundaries |
| Multiple indices advancing/retreating together | What invariant is being maintained? | Rename variables, check bounds, separate algorithms |
| Long `filter(...).map(...).reduce(...)` chain | Is it allocating large intermediate data or losing stop conditions? | Fuse into one pass if measurements show a need |
| `forEach(async ...)` | Does the caller expect to await every operation? | `for...of` + `await` or intentional bounded concurrency |
| Short, clear `for` loop with `break` | Is the stop condition meaningful? | **Can be kept as is** |
| Loop inside an optimized algorithm | Are there non-obvious invariants/complexity? | Keep structure if sound; add tests/comments explaining why |

**What needs removing is confusion**, not the looping syntax itself. A 12-line `for` loop can be clearer than a 4-line pipeline with nested callbacks, outer mutable variables, and an obscure stopping point.

### An Explicit Loop Can State Intent Clearly

```ts
for (const record of records) {
  if (!record.isRelevant) continue;
  if (record.timestampMs < cutoffMs) break;
  process(record);
}
```

This snippet is only valid when **records are sorted newest-to-oldest** and `process` has a matching contract. In this context, `continue` skips a record, whereas `break` stops reading the rest because every subsequent record is older. Without that ordering guarantee, `break` is a bug. Thus, loop comprehensibility cannot be separated from **the data source's contract**.

## 2. Deciding by Intent: Transformation or Control Flow?

Some operations must walk all data under the same rule; they usually fit combinators like `map` and `filter` well. Others must **stop early, preserve side-effect order, or manage resources**; a loop with explicit control flow can fit better.

| Need | Usually Clear Tool | What Must Be Verified |
| --- | --- | --- |
| Transform **every** element independently | `map` | Is the callback pure or does it have side effects? |
| Filter the **entire** array | `filter` | Do all elements need processing? |
| Fold everything into one value | `reduce` or `for...of` | Formula, ordering, and empty-input result |
| Find the first matching element | `find` | Does it stop immediately once found? |
| Check if any element matches | `some` | Can the callback stop early? |
| Scan up to a **sorted time threshold** | `for...of` with `break`; or a prefix iterator | Do not read elements past the threshold |
| Skip invalid records, stop after `limit` items | `for...of` + `continue`/`break` | Results and read count |
| Send async operations **sequentially** | `for...of` + `await` or `for await...of` | Ordering, errors, and cleanup |
| Send independent operations **in bounded parallel** | Controlled concurrency pool/queue | Load limits, result order, retries |
| Retry by attempt count and error type | `for`/`while` with clear stop condition | Idempotency, delay, cancellation |
| Traverse very large data / streams | Iterator/async iterator, single-pass loop | Memory, source closing, and backpressure |

`map` is not “bad,” and `for` is not “good” in every situation. For **small arrays, pure logic, and inspecting all elements**, a pipeline can be shorter and easier to read. For **streams, large arrays, early-stopping rules, or ordered side effects**, an explicit loop is often easier to defend against contract drift.

### Questions Before Choosing a Form

1. Do we actually need to **traverse the entire input**?
2. Which elements are skipped, and which cause us to **stop completely**?
3. Does the source guarantee **ordering** or snapshot consistency?
4. Does the callback perform I/O, mutation, errors, or `await`?
5. On early exit, must an iterator, cursor, or stream be **closed**?
6. Can results be produced incrementally, or is a full intermediate array required?
7. Have performance constraints been **measured**, or are they only guessed?
8. Can a maintainer immediately spot the stopping condition and invariants?

## 3. Case Study: Scanning Transactions Until Reaching Limit or Cutoff

Suppose a monitoring application must fetch **at most N high-value transactions** within a recent time window. Input data is already **sorted descending by timestamp** by the repository (newest first). Each transaction has an ID, Unix timestamp in milliseconds, status, and amount in cents of a unified currency.

Illustrative rules:

- Select only transactions with `status = "POSTED"`.
- Select only amounts with `amountCents >= minAmountCents`.
- Include only transactions with `occurredAtMs >= cutoffInclusiveMs`, **inclusive of the exact cutoff**.
- Preserve newest-to-oldest order in the result.
- Upon encountering an element **older than cutoff**, stop because all following elements are older too.
- Once `limit` results are collected, stop and **do not read further** from the data source.
- `limit = 0` returns an empty array without starting iteration.
- Options must be non-negative safe integers.

This is a **data-scanning example**, not a real fraud-detection system. The data source is assumed to have validated statuses/timestamps/amounts and guaranteed **descending order**. If the source breaks that guarantee, breaking at cutoff can miss records; check upstream or use a different algorithm.

### 3.1. Data Model and Shared Validation

```ts
type TransactionStatus = "PENDING" | "POSTED" | "REVERSED";

type Transaction = Readonly<{
  id: string;
  occurredAtMs: number;
  status: TransactionStatus;
  amountCents: number;
}>;

type SelectedTransaction = Readonly<{
  id: string;
  occurredAtMs: number;
  amountCents: number;
}>;

type ScanOptions = Readonly<{
  cutoffInclusiveMs: number;
  minAmountCents: number;
  limit: number;
}>;

function validateScanOptions(options: ScanOptions): void {
  if (!Number.isSafeInteger(options.cutoffInclusiveMs)
      || options.cutoffInclusiveMs < 0) {
    throw new Error("Invalid cutoff");
  }
  if (!Number.isSafeInteger(options.minAmountCents)
      || options.minAmountCents < 0) {
    throw new Error("Invalid minimum amount");
  }
  if (!Number.isSafeInteger(options.limit)
      || options.limit < 0) {
    throw new Error("Invalid result limit");
  }
}
```

Separating validation from traversal highlights **the options contract**. We do not validate each transaction inside the loop because the repository is assumed to provide valid records; if data comes from an untrusted source, add a validation layer or invalid-record policy with its own tests.

### 3.2. Before Refactoring: Stop Flags and Nested Conditions

```ts
function findHighValueBefore(
  transactions: ReadonlyArray<Transaction>,
  options: ScanOptions
): SelectedTransaction[] {
  validateScanOptions(options);

  const selected: SelectedTransaction[] = [];
  let index = 0;
  let shouldStop = options.limit === 0;

  while (index < transactions.length && !shouldStop) {
    const tx = transactions[index];
    index += 1;

    if (tx.occurredAtMs < options.cutoffInclusiveMs) {
      shouldStop = true;
    } else {
      if (tx.status === "POSTED") {
        if (tx.amountCents >= options.minAmountCents) {
          selected.push({
            id: tx.id,
            occurredAtMs: tx.occurredAtMs,
            amountCents: tx.amountCents
          });

          if (selected.length >= options.limit) {
            shouldStop = true;
          }
        }
      }
    }
  }

  return selected;
}
```

This function can return the right result under the contract, yet **skip**, **collect**, **stop by cutoff**, and **stop by limit** conditions sit inside nested blocks alongside a `shouldStop` flag. When adding a `REVERSED` status or another filter criterion, a maintainer has to inspect every branch carefully.

Keeping a loop **does not mean keeping a confusing shape**. We can clarify conditions while preserving early stopping.

### 3.3. After Refactoring: Explicit `for...of`, One Meaning Per Condition

```ts
function findHighValueTransactions(
  source: Iterable<Transaction>,
  options: ScanOptions
): SelectedTransaction[] {
  validateScanOptions(options);
  if (options.limit === 0) return [];

  const selected: SelectedTransaction[] = [];

  for (const tx of source) {
    // Source is sorted newest -> oldest: all later items are also past cutoff.
    if (tx.occurredAtMs < options.cutoffInclusiveMs) break;

    // Ineligible records do not terminate the scan.
    if (tx.status !== "POSTED") continue;
    if (tx.amountCents < options.minAmountCents) continue;

    selected.push({
      id: tx.id,
      occurredAtMs: tx.occurredAtMs,
      amountCents: tx.amountCents
    });

    // Enough results collected: no need to read subsequent elements.
    if (selected.length === options.limit) break;
  }

  return selected;
}
```

**This is an alternative implementation**, not meant to call both functions in production. The new version accepts `Iterable<Transaction>` instead of only `ReadonlyArray<Transaction>`, allowing synchronous iterators/generators without materializing everything upfront. For sorted array inputs, results match the previous version; widening the input type is an intentional API change that should be verified separately if public.

### 3.4. Why Should This Loop Stay Explicit?

| Statement | Meaning | Why Not Hide It |
| --- | --- | --- |
| `if (limit === 0) return []` | No need to read the source | Source may open an expensive cursor/read |
| `if (occurredAtMs < cutoff) break` | Left the target time window | Depends on **descending sort** guarantee |
| `if (status !== "POSTED") continue` | Skip unposted/reversed transactions | Does **not** stop the scan |
| `if (amountCents < min) continue` | Skip small transactions | Larger transactions may still appear later |
| `selected.push(...)` | Create an independent result record | Avoids returning unnecessary mutable references directly |
| `if (selected.length === limit) break` | Quota reached | Saves source reads, can trigger iterator closing |

Here, `break` and `continue` are not random micro-optimization tricks; they **express the scanning contract**. The function name, variable names, guard order, and comment on data ordering make the loop easy to follow without switching to a functional pipeline.

### 3.5. Scan Flow Diagram

```mermaid
flowchart TD
    A["Validate options"] --> B{"limit = 0?"}
    B -- "Yes" --> Z["Return [] without reading source"]
    B -- "No" --> C["Read next transaction"]
    C --> D{"Source exhausted?"}
    D -- "Yes" --> R["Return results"]
    D -- "No" --> E{"occurredAtMs < cutoff?"}
    E -- "Yes" --> R
    E -- "No" --> F{"POSTED and amount >= min?"}
    F -- "No" --> C
    F -- "Yes" --> G["Append to results"]
    G --> H{"Reached limit?"}
    H -- "Yes" --> R
    H -- "No" --> C
```

The diagram helps distinguish **skipping one element** from **ending the entire loop**. During review, check the placement of the cutoff condition relative to filter conditions: regardless of what `status` a transaction beyond cutoff has, the sorted source permits stopping immediately.

## 4. Why `filter` + `slice` May Not Be a Good Replacement?

One could write an array-based version:

```ts
function findWithPipeline(
  transactions: ReadonlyArray<Transaction>,
  options: ScanOptions
): SelectedTransaction[] {
  validateScanOptions(options);

  return transactions
    .filter(tx => tx.occurredAtMs >= options.cutoffInclusiveMs)
    .filter(tx =>
      tx.status === "POSTED"
      && tx.amountCents >= options.minAmountCents
    )
    .slice(0, options.limit)
    .map(tx => ({
      id: tx.id,
      occurredAtMs: tx.occurredAtMs,
      amountCents: tx.amountCents
    }));
}
```

With a **sorted array, valid inputs, and pure computations**, this code can return **the same result list**. However:

- `Array.prototype.filter` scans **the entire array** before `slice` runs.
- It allocates **intermediate arrays** for each `filter` and `slice`.
- It fails to leverage “once past cutoff, everything after is older.”
- When `limit=0`, the pipeline still runs the filters before `slice(0, 0)`.
- It only accepts an existing array, whereas `for...of` works with an **Iterable** that can pull data lazily.

For **small** arrays, allocating intermediate arrays may be negligible; a pipeline can even read cleaner for pure transforms. For large sources/streams where early exit or bounded allocations matter, an explicit loop is often advantageous.

**Do not assume `for...of` is always faster** than `filter`/`map`. Engines, data size, JIT optimizations, object shapes, and source implementations can shift outcomes. Verify via benchmarks/profiling under realistic loads.

### `find` and `some` Can Also Short-Circuit

Explicit loops are not the only construct with short-circuiting:

```ts
const firstPosted = transactions.find(
  tx => tx.status === "POSTED"
);
const hasReversal = transactions.some(
  tx => tx.status === "REVERSED"
);
```

When the need is simply “first element” or “any element exists,” `find`/`some` can be clearer than `for`. The scanning case combines **multiple stop conditions**, **multiple results**, an **Iterable source**, and a contract against over-reading. Pick the tool to fit **the problem**, not syntax preference.

## 5. Testing Early Stopping: Comparing Results Alone Is Not Enough

A test verifying only that two functions return the same list can miss a major regression: the new version accidentally **reads millions of rows** before returning two items. If the source is an iterator backed by a cursor, that impacts performance and resources.

### 5.1. TypeScript and Vitest Fixtures

```ts
import { describe, expect, it } from "vitest";

const transactions: ReadonlyArray<Transaction> = [
  { id: "PENDING", occurredAtMs: 4000,
    status: "PENDING", amountCents: 99000 },
  { id: "SMALL", occurredAtMs: 3000,
    status: "POSTED", amountCents: 49000 },
  { id: "HIT_A", occurredAtMs: 2000,
    status: "POSTED", amountCents: 70000 },
  { id: "HIT_B", occurredAtMs: 1000,
    status: "POSTED", amountCents: 55000 },
  { id: "OLD", occurredAtMs: 999,
    status: "POSTED", amountCents: 200000 },
  { id: "OLDER", occurredAtMs: 800,
    status: "POSTED", amountCents: 300000 }
];

const options: ScanOptions = {
  cutoffInclusiveMs: 1000,
  minAmountCents: 50000,
  limit: 2
};
```

Transaction `HIT_B` at **the exact cutoff** must be included; transaction `OLD` has a huge amount yet is **older than cutoff** and must be excluded. This distinguishes bugs using `<=` instead of `<`.

### 5.2. Testing Equivalent Results on Arrays

```ts
describe("high-value transaction scan", () => {
  it("preserves results and order before/after", () => {
    const expected: SelectedTransaction[] = [
      { id: "HIT_A", occurredAtMs: 2000, amountCents: 70000 },
      { id: "HIT_B", occurredAtMs: 1000, amountCents: 55000 }
    ];

    expect(findHighValueBefore(transactions, options))
      .toEqual(expected);
    expect(findHighValueTransactions(transactions, options))
      .toEqual(expected);
  });

  it("still validates parameters before iterating", () => {
    expect(() => findHighValueTransactions(transactions, {
      ...options, limit: -1
    })).toThrow("Invalid result limit");

    expect(() => findHighValueTransactions(transactions, {
      ...options, minAmountCents: Number.NaN
    })).toThrow("Invalid minimum amount");
  });
});
```

If tests only check `findHighValueBefore(...) === findHighValueTransactions(...)` without an independent expected result, both could be equally wrong. Expected values should derive from the **confirmed contract**.

### 5.3. Testing Exactly Which Elements Were Read

Create a generator recording every time the source actually yields an item:

```ts
function* tracedTransactions(
  items: ReadonlyArray<Transaction>,
  visited: string[],
  onClose: () => void
): Generator<Transaction> {
  try {
    for (const item of items) {
      visited.push(item.id);
      yield item;
    }
  } finally {
    onClose();
  }
}
```

Now verify the `for...of` loop stops as soon as two results are collected:

```ts
it("does not read records after reaching limit", () => {
  const visited: string[] = [];
  let closed = 0;

  const result = findHighValueTransactions(
    tracedTransactions(transactions, visited, () => { closed++; }),
    options
  );

  expect(result.map(tx => tx.id)).toEqual(["HIT_A", "HIT_B"]);
  expect(visited).toEqual(["PENDING", "SMALL", "HIT_A", "HIT_B"]);
  expect(closed).toBe(1);
});
```

`OLD` and `OLDER` are never yielded. With a **synchronous generator**, when `for...of` exits early via `break`, JavaScript calls the iterator's `return()` (if present), executing the generator's `finally` block. Thus the test simultaneously verifies **no over-reading** and **iterator closure**.

Test stopping by cutoff before reaching limit:

```ts
it("stops at the first record older than cutoff", () => {
  const visited: string[] = [];

  const found = findHighValueTransactions(
    tracedTransactions(transactions, visited, () => {}),
    { ...options, limit: 10 }
  );

  expect(found.map(tx => tx.id)).toEqual(["HIT_A", "HIT_B"]);
  expect(visited).toEqual([
    "PENDING", "SMALL", "HIT_A", "HIT_B", "OLD"
  ]);
  // OLD is read to detect passing cutoff; OLDER is not read.
});
```

The `limit=0` case does not even start iterating:

```ts
it("limit=0 does not start the iterator", () => {
  let started = 0;

  function* source(): Generator<Transaction> {
    started++;
    yield transactions[0];
  }

  const found = findHighValueTransactions(source(), {
    ...options, limit: 0
  });

  expect(found).toEqual([]);
  expect(started).toBe(0);
});
```

These tests are valuable when **read count is part of a performance/resource contract**. If the source is simply a small in-memory array with no early-exit requirement, that level of detail may be unnecessary.

## 6. Why Does Data Ordering Determine `break` Correctness?

In the scan case, breaking when `tx.occurredAtMs < cutoff` is only correct if data is **already sorted descending**. An unordered source could contain:

```text
t=4000: eligible
t=900:  old, triggers break
t=3000: eligible but missed
```

Replacing `for` with `filter` could accidentally “fix” the missed-record bug because `filter` scans everything; however, it also **changes how many records are read and may violate intended business rules**. Do not call that a behavior-preserving refactor before verifying the source contract.

### Three Approaches Depending on Context

1. **Source guarantees ordering:** repository/query adds `ORDER BY occurred_at DESC` with an appropriate tie-breaker; integration tests verify real data order.
2. **Source does not guarantee ordering:** do not `break` on cutoff; scan all items or sort beforehand per confirmed rules.
3. **Paginated cursor source:** design APIs/limits to stop querying at the data layer, handling empty pages, query failures, snapshot consistency, and cursor closing.

If timestamps can tie and deterministic pagination order is needed, sort by `(occurredAtMs DESC, id DESC)` or a storage-appropriate key. This is a **data-contract detail**, not merely swapping loop syntax.

## 7. Asynchronous Loops: Preserving Order with `for await...of` and `await`

An async source such as a database cursor, stream, or message reader yields records incrementally. When each element requires **side effects executed sequentially**, `for await...of` makes both waiting for data and waiting for side effects explicit.

Suppose the system exports **at most N paid orders** to a sink. Unpaid orders are skipped; each export must **complete** before starting the next; failures must reject the returned Promise.

### 7.1. Explicit Control Flow

```ts
type ExportOrder = Readonly<{
  id: string;
  status: "OPEN" | "PAID";
}>;

async function exportPaidOrders(
  source: AsyncIterable<ExportOrder>,
  send: (orderId: string) => Promise<void>,
  maxToExport: number
): Promise<number> {
  if (!Number.isSafeInteger(maxToExport) || maxToExport < 0) {
    throw new Error("Invalid export limit");
  }
  if (maxToExport === 0) return 0;

  let exported = 0;

  for await (const order of source) {
    if (order.status !== "PAID") continue;

    await send(order.id);
    exported++;

    if (exported === maxToExport) break;
  }

  return exported;
}
```

**Meaningful flow control:**

- `continue` does not prevent reading the next order; it only skips unpaid orders.
- `await send` ensures **the previous order finishes** before starting to send the next.
- `exported++` happens **only after `send` resolves**; failed sends are not counted as exported.
- `break` stops reading once the export quota is reached.
- If the source is an async generator with `finally`, exiting early via `break` triggers closing the async iterator per protocol.
- `maxToExport=0` performs zero source reads.

This is sequential processing **per the illustrative contract**. If high throughput is required, bounded concurrency and idempotency may be needed; do not assume all async tasks should run sequentially.

### 7.2. Why Is `forEach(async ...)` Not Equivalent?

```ts
// Counterexample: forEach does not await callback Promises.
async function unsafeExport(
  orders: ExportOrder[],
  send: (orderId: string) => Promise<void>
): Promise<void> {
  orders.forEach(async order => {
    if (order.status === "PAID") {
      await send(order.id);
    }
  });
  // The function can finish while send calls are still running.
}
```

`Array.prototype.forEach` does not await Promises returned by callbacks. Completion order can differ from array order; callback failures may not propagate to `unsafeExport`'s returned Promise. Switching to `Promise.all(orders.map(...))` **awaits the Promises**, but **launches multiple tasks concurrently** and does not guarantee ordered side-effect completion.

The right question to ask: **is the contract sequential, unbounded parallel, or bounded parallel?** Choose a loop or concurrency pool based on the answer, not line count.

### 7.3. Testing Order, Limits, and Async Generator Cleanup

```ts
import { describe, expect, it } from "vitest";

describe("exportPaidOrders", () => {
  it("exports sequentially and closes source when limit is reached", async () => {
    const trace: string[] = [];

    async function* orders(): AsyncGenerator<ExportOrder> {
      try {
        for (const order of [
          { id: "OPEN", status: "OPEN" as const },
          { id: "A", status: "PAID" as const },
          { id: "B", status: "PAID" as const },
          { id: "C", status: "PAID" as const }
        ]) {
          trace.push("read:" + order.id);
          yield order;
        }
      } finally {
        trace.push("close");
      }
    }

    const count = await exportPaidOrders(
      orders(),
      async id => { trace.push("send:" + id); },
      2
    );

    expect(count).toBe(2);
    expect(trace).toEqual([
      "read:OPEN", "read:A", "send:A",
      "read:B", "send:B", "close"
    ]);
  });

  it("propagates send errors and closes source", async () => {
    const trace: string[] = [];

    async function* orders(): AsyncGenerator<ExportOrder> {
      try {
        yield { id: "A", status: "PAID" };
        yield { id: "B", status: "PAID" };
      } finally {
        trace.push("close");
      }
    }

    await expect(
      exportPaidOrders(
        orders(),
        async id => {
          trace.push("send:" + id);
          if (id === "A") throw new Error("Export failed");
        },
        2
      )
    ).rejects.toThrow("Export failed");

    expect(trace).toEqual(["send:A", "close"]);
  });
});
```

Mocked tests do not call external services. When swapping in a real cursor or network stream, verify whether **`iterator.return()/close()`** actually releases resources under the library's contract; avoid assuming every `AsyncIterable` automatically frees connections after `break`. If cleanup itself can fail, define an **error-priority policy** and write appropriate tests.

### 7.4. Sequentiality vs. Retry Correctness

A `send` call may have succeeded and produced a side effect even though the callback times out with an error. **Retrying** without idempotency can send twice. Using `for await` preserves order, yet does not guarantee exactly-once delivery, atomic commits, or recoverability. You need retry contracts, idempotency keys, and transactions/outboxes matching the real system.

## 8. Retries Are Another Case to Keep an Explicit Loop with Clear Termination

A retry loop typically has several branches: which errors are retryable, when attempts run out, whether there is delay or mid-flight cancellation? Hiding all of that inside a `reduce` or hard-to-read recursive callbacks can make error paths difficult to verify.

```ts
async function retryOperation<T>(
  action: () => Promise<T>,
  isRetryable: (error: unknown) => boolean,
  waitBeforeNextAttempt: (attempt: number) => Promise<void>,
  maxAttempts: number
): Promise<T> {
  if (!Number.isSafeInteger(maxAttempts) || maxAttempts <= 0) {
    throw new Error("Invalid attempt limit");
  }

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      return await action();
    } catch (error) {
      if (attempt === maxAttempts || !isRetryable(error)) {
        throw error;
      }
      await waitBeforeNextAttempt(attempt);
    }
  }

  throw new Error("Unreachable retry state");
}
```

Things readable directly from this code:

- `maxAttempts` is **total attempts**, not retries after the first try.
- `return await action()` keeps rejections inside the `try/catch` block for error classification.
- **Non-retryable** errors or exhausted attempts are rethrown.
- Delays happen only **between attempts**, not after the final attempt.
- If `waitBeforeNextAttempt` fails, the delay error propagates rather than being silently swallowed.
- Cancellation, timeouts, jitter, and idempotency policies must be added according to real requirements.

A “refactor” changing this loop to `Promise.all` would **launch multiple `action` calls simultaneously**, completely breaking sequential retry semantics. Do not alter control flow just to shorten code.

## 9. Resource Management: `break`, `return`, and `finally`

For iterators, generators, files, cursors, streams, or connections with explicit lifecycles, stopping conditions must pair with **cleanup**.

### 9.1. Iterators/Generators with `finally`

```ts
function* readWithCleanup(
  values: ReadonlyArray<number>,
  onClose: () => void
): Generator<number> {
  try {
    for (const value of values) yield value;
  } finally {
    onClose();
  }
}

let closeCount = 0;
for (const value of readWithCleanup(
  [1, 2, 3], () => { closeCount++; }
)) {
  if (value === 2) break;
}
// closeCount === 1
```

With **generators**, `break` closes the iterator per protocol and runs `finally`. However, not every custom iterator has similar cleanup mechanics. Check the library contract: does `return()` exist, does it actually close the cursor, and how are cleanup errors recorded?

### 9.2. Do Not Open Resources Before Needed and Leave Them Dangling

When `limit=0`, the scan function returns `[]` before starting iteration. Yet **if the caller already opened a cursor before passing it in**, returning early does not guarantee the cursor was closed. API design may require a **cursor factory invoked after parameter validation**, or a caller-side `try/finally` boundary to close the source even when not iterated.

Library-agnostic resource management principle:

```ts
interface Cursor<T> {
  readNext(): Promise<T | undefined>;
  close(): Promise<void>;
}

async function withCursor<T, R>(
  createCursor: () => Promise<Cursor<T>>,
  work: (cursor: Cursor<T>) => Promise<R>
): Promise<R> {
  const cursor = await createCursor();
  try {
    return await work(cursor);
  } finally {
    await cursor.close();
  }
}
```

The key point is **whoever opens the source owns closing it**, keeping pure calculation logic decoupled from DB details. If `close()` also fails after `work` threw, error precedence must be clearly defined: `finally` code can raise another error and does not automatically preserve the original error. Important cases need tests and logging/cleanup rules.

### 9.3. `continue` Must Not Bypass Manual Cleanup

If each iteration acquires its own resource, calling `continue` before closing it can leak:

```ts
for (const task of tasks) {
  const handle = await acquireHandle(task);
  try {
    if (task.shouldSkip) continue;
    await processWithHandle(task, handle);
  } finally {
    await handle.close();
  }
}
```

`finally` runs even when `continue` or `break` exits the `try` block. If `handle` is acquired **before** `try` and `acquireHandle` fails, there is no handle to close—a valid state to distinguish. Likewise, if processing fails, cleanup still runs, requiring a policy for cleanup errors.

## 10. Performance: Prove Instead of Guessing

There are usually three distinct aspects: **complexity**, **memory allocation**, and **I/O behavior**.

### 10.1. Comparing Work Done by the Two Scan Approaches

Suppose a source has `n` transactions, we want at most `k` results, and the first record older than cutoff appears after `m` items.

| Approach | Elements Inspected | Extra Memory | Notes |
| --- | --- | --- | --- |
| `for...of` with `break` | Up to cutoff or `k` matches; worst case `O(n)` | `O(k)` for results | Can stop iterator/cursor |
| `filter → filter → slice → map` on array | First filter scans all `n` elements | Potentially `O(n)` for intermediate arrays | Clear for small data, does not stop early |
| `find`/`some` | Stops at first matching element | `O(1)` if not building large results | Only for “first/exists” questions |
| SQL/query with `WHERE`, `ORDER BY`, `LIMIT` | Depends on DB plan/index | Depends on DB/cursor | Often most efficient if filtering is pushed to storage |
| Iterator pipeline supporting `takeWhile`/`take` | Can stop early if lazy and properly implemented | Depends on API | Check runtime, semantics, and closing behavior |

These are **algorithmic estimates**, not benchmarks of a specific engine or database. Returned items still require `O(k)` memory when returning an array. Allocating multiple intermediate arrays in JavaScript has a cost, though JIT/caches and real workload sizes decide the actual difference.

### 10.2. What to Measure

- Processing time at production-representative data sizes and distributions.
- Number of records read by the repository/cursor, pages fetched, or queries issued.
- Peak memory, intermediate object counts, and garbage-collection activity if relevant.
- Throughput under concurrent requests, not just one isolated loop.
- Early-exit frequency: does it usually hit `limit` first, cutoff first, or scan to the end?
- External processing and connection overhead compared to JavaScript loop overhead.
- Impact when the source is unsorted or requires sorting: sorting is typically `O(n log n)` and can dominate cost.

Do not optimize based on a tiny microbenchmark of 10-element arrays if the real application is waiting on database or network I/O. Likewise, do not let optimizations alter side-effect order, output data, or exceptions.

### 10.3. When Is Merging Loops Reasonable?

If a pipeline allocates large intermediate arrays and profiling shows **memory or time is an actual bottleneck**, merging into a single pass can be justified. However, if `map`/`filter` is short, pure, and easy to review, keeping the pipeline usually aids maintainability. **Performance is a verifiable reason, not a default excuse to keep every `for` loop.**

## 11. Relationship to Other Code Smells

| Smell | Connection to Confusing Loops | Verification Before Editing |
| --- | --- | --- |
| **Long Method** | One loop validates, computes totals, calls gateways, and writes state | Can pure parts be extracted with Extract Function while keeping control flow in the coordinator? |
| **Duplicate Code** | Multiple loops compute the same rule in different places | Do they share exact semantics and boundary rules, or just syntax? |
| **Large Class** | One service contains many loops handling independent responsibilities | Do data and behavior belong to different owners? |
| **Feature Envy** | A loop reads many fields of another object to decide behavior | Does behavior belong on the domain object, policy, or use case? |
| **Shotgun Surgery** | Changing transaction selection criteria requires editing multiple loops | Should a shared named predicate/policy function exist? |
| **Mutable Data** | A loop updates scattered state variables or caches | Are invariants and a single mutation owner established? |
| **Comments Masking Problems** | “Step 1/2/3” comments divide a complex loop | Would naming/extracting functions make comments redundant without losing the “why”? |

Do not cram every loop into `reduce` to cure Duplicate Code: a shared predicate or domain method may be the right reuse point, while **stop conditions and side-effect ordering** remain in the specific use case.

## 12. Common Refactoring Traps

### 12.1. Treating `break` and `continue` as Things to Eliminate

`break` may literally express the contract “stop when enough data is found”; `continue` may literally express “skip ineligible records and keep searching.” What matters is **whether conditions are named and ordered properly**, not counting occurrences of those two keywords.

### 12.2. Using `reduce` to Hide Control Flow

```ts
// Counterexample: still visits every element, using a hidden flag state.
const result = transactions.reduce(
  (state, tx) => {
    if (state.done) return state;
    // Manually check cutoff, limit, status ...
    return state;
  },
  { done: false, items: [] as SelectedTransaction[] }
);
```

On arrays, `reduce` still invokes the callback for remaining elements even after `done` becomes `true`. It expresses aggregations well, yet **does not natively provide `break`**. When true short-circuiting is needed, `for...of`/`find`/lazy iterators are clearer.

### 12.3. Dropping `await` to Shorten a Loop

```ts
// Not equivalent to a sequential sending loop.
for (const order of orders) {
  void send(order.id);
}
```

This launches work without waiting; error flow and completion order change. Use fire-and-forget only with explicit **job tracking, error handling, retries, idempotency, and shutdown mechanisms**; do not remove `await` during a style-only refactor.

### 12.4. Switching Sequential to Unbounded Parallel

`Promise.all(items.map(send))` starts many tasks simultaneously, risking backend overload, shared-state races, or altered call order. When throughput requires parallelism, use a **concurrency limit**, backpressure, and tests verifying concurrent-task bounds rather than assuming “parallel is always faster and right.”

### 12.5. Changing `<` to `<=` When Extracting Predicates

In the **inclusive** cutoff example, the stop condition is `tx.occurredAtMs < cutoff`. Using `<=` drops records right at the cutoff. Testing boundary `1000` is a simple yet vital check.

### 12.6. Confusing “Skip” with “Stop” Conditions

`status !== "POSTED"` only skips the current record; it does not prove later records are invalid. Turning `continue` into `break` can drop valid transactions. Conversely, cutoff on a sorted source justifies `break`; using `continue` needlessly scans all remaining older records.

### 12.7. Checking `limit=0` After Already Reading the Source

A function that creates an iterator or queries first and checks `limit` afterward can perform unnecessary I/O. Cursor creation timing and closing ownership sit at the boundary; test against the real implementation.

### 12.8. Forgetting Closures/Iterators Have Side Effects

Reading a generator may increment counters, fetch pages, acquire locks, or emit events. Switching from an early-stopping loop to an eager pipeline can **change observable behavior**, not just CPU usage. Verify whether those side effects are valid and must be preserved.

### 12.9. Extracting Too Many Tiny Helpers Breaks Flow

`processTransaction()` calling `checkCutoff()`, `checkStatus()`, `checkAmount()`, and `appendResult()` can force readers across files to understand a 10-line loop. Extract only parts with **clear domain names, shared rules, or significant complexity**; keep critical stopping decisions visible near the loop.

### 12.10. Optimizing at the Wrong Layer

If the source is a large database, pushing `WHERE`/`ORDER BY`/`LIMIT` into the query matters far more than choosing `for` vs. `filter` in JavaScript. However, pushing conditions to the DB requires checking **null semantics, timezones, collations, snapshots, ordering, and pagination contracts**; do not alter results silently.

## 13. Decision Workflow: Keep or Replace a Loop

```mermaid
flowchart TD
    A["See hard-to-read loop or long pipeline"] --> B["Document results, stop conditions, ordering, errors"]
    B --> C["Identify source, scale, and side effects"]
    C --> D{"Needs short-circuit or I/O control?"}
    D -- "Yes" --> E["Prefer explicit loop/iterator"]
    D -- "No" --> F["Compare map/filter/reduce/find vs. loop"]
    E --> G["Simplify guards, continue, break, and variable names"]
    F --> G
    G --> H["Lock behavior with before/after tests"]
    H --> I["Test read count, ordering, cleanup as needed"]
    I --> J{"Performance constraints?"}
    J -- "Yes" --> K["Benchmark/profile realistic load"]
    J -- "No" --> L["Prioritize readability, low coupling"]
    K --> M{"Contract and gains both met?"}
    L --> M
    M -- "No" --> N["Revisit abstraction / keep old form"]
    M -- "Yes" --> O["Complete evidence-backed refactor"]
```

### Step 1 — Write the Contract Before Changing Style

Who guarantees source ordering? Which conditions skip, and which stop? Are results bounded? Could there be errors or async callbacks? A loop optimized with short-circuiting can change semantics when converted to a pipeline.

### Step 2 — Distinguish Complexity from Poor Naming

A `while` loop with many flags may simply need conversion to `for...of` and guard clauses. A `for` loop executing multiple business tasks may need Extract Function or Move Method. Do not apply the same solution to both.

### Step 3 — Verify Inputs and Edge Cases

For transaction scanning: sorted input, inclusive cutoff, inclusive minimum, `limit=0`, statuses other than `POSTED`, fewer matches than `limit`, empty data, and throwing sources. For async: order, errors, cancellation, and resources.

### Step 4 — Test at the Appropriate Observation Level

For pure array calculations: testing outputs and errors is foundational. For lazy/stream sources: test read counts and cleanup. For async side effects: test execution traces and failure paths. **Do not force every loop to carry identical test scaffolding** if no matching contract exists.

### Step 5 — Measure When Performance Is Part of the Rationale

Establish a baseline of the old implementation, benchmark on representative data, and measure memory/I/O too. A change solely to cut line count that slows down or over-reads a large source is a regression.

### Step 6 — Review Responsibility Scope

A condition helper `isHighValuePosted(tx, min)` can be reused if multiple use cases share the exact same policy; meanwhile, cutoff/limit decisions belong to the specific scan flow. Do not build a `universalScan(options, callbacks...)` with dozens of flags just to merge every loop.

### Step 7 — Document Non-Obvious Reasons for Keeping a Loop

A brief comment noting **the source is sorted descending, enabling break at cutoff** can be very helpful. Do not write `// loop over list` or `// add item` when code is already clear. Comments preserve rationale; tests preserve contracts.

## 14. Practice Exercises

### Exercise A — `break` or `continue`?

A transaction stream is sorted newest-to-oldest, with `cutoff=1,000`. You encounter:

```text
4000: PENDING
3000: POSTED, 20,000 cents
2000: POSTED, 70,000 cents
1000: POSTED, 60,000 cents
 999: POSTED, 500,000 cents
 800: POSTED, 600,000 cents
```

You need two `POSTED` transactions ≥ 50,000 cents within the cutoff. Where do you stop and where do you skip? Does record `999` need to be read?

*Hint:* `continue` on `PENDING` and the 20,000 record; collect timestamps 2,000 and 1,000; `break` once two results are collected, so `999` is **not read**. If `limit` were higher, `999` would be read to detect passing the cutoff and then stop without reading `800`.

### Exercise B — Shorter-Looking Pipeline

A PR replaces a cutoff-breaking `for...of` loop with `records.filter(...).slice(0, 2)`. Result unit tests still pass. What extra tests or measurements are needed before concluding it is better?

*Hint:* Records/DB pages read, iterator closing once limit is hit, peak memory, runtime at realistic scale, `limit=0` behavior, and source ordering assumptions. Test with a traced generator to verify early stopping.

### Exercise C — Unawaited Async Callback

A service runs `orders.forEach(async order => await charge(order))` and returns “completed.” What is wrong, and which construct should be chosen if the requirement is **charging sequentially**?

*Hint:* `forEach` does not await callback Promises; use `for...of` with `await`, and test ordering, errors, and invocation count. Real payment charging also needs idempotency and transactions/compensation, not just a syntax change.

### Exercise D — When Does Parallelism Help?

You need to upload 10,000 independent images; the backend allows at most 5 concurrent requests, and completion order does not matter. Must you use a sequential loop?

*Hint:* No. Use a concurrency pool capped at 5, with appropriate retries/idempotency and backpressure. Plain `Promise.all` over all 10,000 items does not enforce the concurrency cap. Test the bound on in-flight tasks.

### Exercise E — Iterator Leak on Early Exit

An adapter opens a DB cursor, creates a generator, and returns it to a use case. The use case finds two results and executes `break`, yet the connection is not returned to the pool. What should you investigate?

*Hint:* Does the iterator have `return()/finally` closing the cursor? Who opens and who closes it? When an error occurs mid-iteration, does `finally` run? Add resource integration tests, not just return-value tests.

### Exercise F — Loop with Confusing Stop Flags

A function uses `while (!done)`; each branch updates `done`, `found`, and `index`. You want to refactor without changing behavior. Outline the process.

*Hint:* Record invariants and stop cases; test edge cases and side effects; convert to a loop with clear conditions using guards/`continue`/`break`; compare processed element counts and cleanup; benchmark if performance motivated the refactor.

### Exercise G — Semantics Depending on Sorted Data

A repository drops `ORDER BY created_at DESC`, while the scanning loop still executes `break` on encountering an old record. Pre-sorted array tests still pass. What bug can happen?

*Hint:* Newer records appearing after an older record in indeterminate order can be missed. Add integration tests with out-of-order data, confirm the sorting contract and tie-breaker, rather than “fixing” only the loop while ignoring the data source.

### Exercise H — Retries and Idempotency

A payment submission is retried 3 times on timeout. The first request may have succeeded on the partner's side while the response was lost. Is writing a clear `for` loop safe enough?

*Hint:* No. You need idempotency keys and a result-reconciliation contract; control retryable errors, timeouts, backoff, cancellation, and test against duplicate charges. A loop clarifies flow, not transaction design.

### Loop Review Card Template

```text
Loop:                findHighValueTransactions
Intent:              Fetch up to N POSTED transactions >= min within cutoff
Source:              Iterable sorted by occurredAtMs descending
Valid inputs:        cutoff/min/limit are non-negative safe integers
Skip one record:     PENDING/REVERSED or amount < min
Stop whole loop:     occurredAtMs < cutoff or limit reached
Boundaries:          cutoff inclusive, min inclusive, limit=0
Output:              Snapshot list in source order
Side effects:        Reads iterator, may require close; no I/O in body
Performance contract: Do not read elements after enough results found
Risks:               Source loses order, iterator not closed, oversized numbers
Chosen technique:    for...of + guards + continue/break
Tests:               Results, boundaries, visited, finally, iterator start
Measurements:        Element count, memory, CPU/I/O on representative load
Non-goals:           Do not alter policy, cutoff, ordering, or errors
```

## Key Takeaways

**Keep an explicit loop when control flow or performance is a meaningful part of the contract.** `break` stops at a cutoff or once enough results are found; `continue` skips an element while continuing the search; `await` inside a loop clarifies side-effect sequence; `finally` and the iterator protocol manage resources. A `map/filter/reduce` pipeline can fit pure transformations on small arrays nicely, yet is not an automatic replacement for early stopping, streaming, or retries. Verify with **ordered inputs, output and boundary tests, read-count traces, cleanup checks, async tests, and realistic profiling**. Successful refactoring makes flows easier to understand and maintain **without sacrificing timely stopping, side-effect order, or required resource bounds**.
