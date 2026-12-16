# Verifying Ordering, Early Stopping, Side Effects, and Empty-Data Handling

A loop may be only a few lines long and still be harder to understand than a long method. Readers must deduce **which element is evaluated first**, **when iteration stops**, **which actions already happened before stopping**, and **what is returned when the list contains no matching elements**. Replacing `for` with `find`, `filter`, `reduce`, or an asynchronous chain without understanding those four points can make code look tidier while quietly changing behavior.

For example, a requirement to “select the first eligible order” does not permit silently changing to “select any order,” and “reserve stock once” is not the same as “attempt reserving in every callback and take whichever finishes first.” The issue is **loop semantics**, not whether modern syntax is used.

This lesson belongs to the **Confusing Loops** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. Within the scope of learning to spot code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, we practice uncovering responsibility and maintenance risks via **usage context, tests, and metrics**, and then choosing appropriate refactorings rather than transforming loops mechanically.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **input order**, **business priority order**, **side-effect invocation order**, and **completion order of asynchronous tasks**.
- Detect when in-place `sort` mutates input data, when a comparator lacks a tie-breaker, and when a data source does not guarantee ordering.
- Understand differences among `break`, `continue`, `return`, `find`, `some`, `every`, `filter`, `reduce`, and `forEach`.
- Explain why `forEach(async ...)` typically **does not await** async callbacks and why `return` inside its callback cannot exit the outer loop.
- Inspect loops with side effects: database writes, stock reservations, event emissions, API calls, mutating the iterated array, or updating shared state.
- Explicitly define behavior for **empty lists**, **no matching elements**, **missing data**, and **error results**.
- Write tests that catch ordering, early-exit, retry, concurrency, and empty-data bugs rather than testing only the happy path.
- Choose `Extract Function`, `Separate Query from Modifier`, `Replace Loop with Pipeline`, or keeping an explicit loop depending on clarity and contract.

## 2. Four Questions to Answer Before Editing a Loop

| Question | Business Example | What Can Go Wrong If Guessed |
| --- | --- | --- |
| **Which order?** | Prioritize earliest-created order; break ties by smaller ID | Picking the wrong customer; inconsistent quotes across runs |
| **Where does it stop?** | Stop at the first eligible order | Scanning further and triggering multiple write operations |
| **Which side effects?** | Reserve stock for exactly one selected order | Double-writing; sending notifications before commit |
| **What does empty mean?** | If no valid order exists, return `null` without writing | Unclear exceptions, wrong defaults, emitting empty events |

These four questions are interconnected. For example, if a loop stops early, it does not read later elements. That fits a requirement to find the “first element,” yet is **wrong** if the contract requires detecting all invalid data before writing.

A refactor that merely “shaves off a few lines” while changing one of those four answers is a **behavioral change**, requiring its own rationale and tests.

## 3. Running Case: Picking the Next Order to Reserve Stock

Suppose an internal worker receives a list of orders awaiting dispatch. Simplified problem statement:

1. Consider only orders with status `READY`.
2. The order must have at least one line item, and every quantity must be a positive safe integer.
3. Select the **earliest-created order** by `createdAtEpochMs`.
4. If two orders share the same timestamp, choose `id` in deterministic lexicographical order.
5. **Attempt reserving inventory for only the single selected order.** If reservation fails, this run returns an error; **do not automatically fall back to the next order**.
6. If the list contains no eligible candidate, return `null` and **do not call the write repository**.
7. Do not mutate the input array or input objects.

This is a **hypothetical contract for learning**, not the queuing rule of every system. Real policies may prioritize VIP customers, delivery deadlines, starvation prevention, or trying another candidate if reservation fails. What matters is stating those rules **before** choosing the loop.

### Sample Data

~~~typescript
type CandidateStatus = "READY" | "BLOCKED" | "COMPLETED";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderCandidate = Readonly<{
  id: string;
  createdAtEpochMs: number;
  status: CandidateStatus;
  lines: ReadonlyArray<OrderLine>;
}>;

interface InventoryReservation {
  reserve(orderId: string): Promise<void>;
}

const candidates: ReadonlyArray<OrderCandidate> = [
  {
    id: "order-C",
    createdAtEpochMs: 300,
    status: "READY",
    lines: [{ sku: "P-1", quantity: 2 }]
  },
  {
    id: "order-A",
    createdAtEpochMs: 100,
    status: "BLOCKED",
    lines: [{ sku: "P-2", quantity: 1 }]
  },
  {
    id: "order-B",
    createdAtEpochMs: 200,
    status: "READY",
    lines: [{ sku: "P-3", quantity: 1 }]
  }
];

// Correct result per contract: select order-B, attempt reserve once.
~~~

`createdAtEpochMs` in this example is a numeric timestamp. When real data comes from APIs/databases, check finite validity, clock sources, and timezones before using it for prioritization.

## 4. Smelly Design: Iteration, Sorting, and Writing Mixed Together

An implementation that is easy to write yet hard to verify:

~~~typescript
async function reserveNextBefore(
  input: OrderCandidate[],
  inventory: InventoryReservation
): Promise<string | null> {
  // sort() mutates the input array directly.
  input.sort((a, b) => a.createdAtEpochMs - b.createdAtEpochMs);

  let reservedId: string | null = null;

  input.forEach(async order => {
    if (order.status !== "READY" || order.lines.length === 0) {
      return;
    }

    await inventory.reserve(order.id);
    reservedId = order.id;
    return;
  });

  return reservedId;
}
~~~

Specific issues to flag:

- `sort` mutates the exact array passed by the caller. If the caller still uses the original order, it is silently altered.
- The comparator looks only at timestamp; it does not specify how ties are broken.
- `forEach` invokes the callback for **every element**. `return` inside the callback only exits that callback, **not the whole `forEach`**.
- `forEach` does not await Promises returned by the `async` callback. The outer function can return `null` **before any `reserve` finishes**.
- Multiple `READY` orders can trigger `reserve` together, violating “try only one order.”
- `reservedId` is shared state updated after `await` points; its final value can depend on completion order rather than priority order.
- The snippet also fails to check individual line quantities; “having lines” does not mean every line is valid.

This is an intentionally broken example. **Do not use it as a real implementation.**

### 4.1. Bug Cause Map

~~~mermaid
flowchart TD
    A["Receive candidate list"] --> S["In-place sort<br/>mutates input"]
    S --> F["forEach(async callback)"]
    F --> R1["reserve order-B"]
    F --> R2["reserve order-C"]
    F --> O["Outer function returns<br/>without awaiting callbacks"]
    R1 --> X["Side effects may finish after response"]
    R2 --> X
~~~

The diagram illustrates the possibility of multiple side effects occurring, without claiming they always complete in B-then-C order. With asynchrony, **start order** and **completion order** must be distinguished.

## 5. Ordering: One Word, Many Different Contracts

### 5.1. Array Order Is Not Automatically Business Priority Order

~~~typescript
const inputIds = ["order-C", "order-A", "order-B"];
~~~

This order may reflect response arrival time, database insertion order, pagination, or a query lacking `ORDER BY`. If the requirement is “prioritize the oldest order,” you cannot assume “the first array element” is the oldest unless **the data source guarantees it by contract**.

In SQL without `ORDER BY`, result order **is not guaranteed** for business purposes. When picking the first element across multiple pages, consider cross-page ordering, stability, and data changing between page fetches.

### 5.2. In-Place `sort` Mutates Input

~~~typescript
const priorities = [3, 1, 2];
const aliases = priorities;

priorities.sort((a, b) => a - b);

console.log(priorities); // [1, 2, 3]
console.log(aliases);    // [1, 2, 3]: same reference mutated
~~~

If the caller expects the array to retain its original order for display or audit, sorting in place is an **unexpected side effect**. One option:

~~~typescript
const ordered = [...priorities].sort((a, b) => a - b);
// priorities was already [1, 2, 3] from the previous snippet;
// in new code, start from the original unsorted array.
~~~

Note: copying an array with spread is a **shallow copy**. It prevents altering the original array's element order, but **does not** protect child objects if code mutates their properties afterward.

### 5.3. Tie-Breaking

If comparing timestamps alone:

~~~typescript
orders.sort((a, b) => a.createdAtEpochMs - b.createdAtEpochMs);
~~~

two orders with equal `createdAtEpochMs` are treated as equivalent by the comparator. Modern JavaScript guarantees `Array.prototype.sort` is stable, so tied elements preserve input order. However, if input order itself is unguaranteed, **which one gets picked first** can still vary.

When business logic needs deterministic results across sources:

~~~typescript
function compareCandidate(
  a: OrderCandidate,
  b: OrderCandidate
): number {
  const byTime = a.createdAtEpochMs - b.createdAtEpochMs;
  if (byTime !== 0) return byTime;

  // Use ID ordering chosen by the example contract.
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}
~~~

This comparator's contract assumes finite timestamps small enough that their difference is finite. In real applications, validate values at boundaries; for IDs, use a tie-breaker order confirmed by business rules rather than assuming string IDs always reflect creation order.

### 5.4. Execution Order and Completion Order Are Not the Same

- `for...of` with `await` inside typically runs **sequentially** in iteration order.
- `Promise.all(items.map(async ...))` starts multiple tasks and lets them run **concurrently**; the results array matches **input positions**, yet side effects may complete in **a different order**.
- A stream or event source may emit elements in its own order, not business priority order.

Therefore, switching from sequential to concurrent is not a neutral optimization when operations have side effects or order dependencies.

## 6. Early Stopping: `return`, `break`, `continue`, and Callback `return`

In an explicit loop:

~~~typescript
function firstPositive(values: readonly number[]): number | null {
  for (const value of values) {
    if (value <= 0) {
      continue; // Skips only the current element.
    }

    return value; // Exits the entire function at the first valid element.
  }

  return null;
}
~~~

Keywords have distinct meanings:

| Construct | Meaning | Example |
| --- | --- | --- |
| `continue` | Skip remainder of current iteration, move to next | Skip `BLOCKED` orders |
| `break` | Exit the nearest enclosing loop | Found a candidate and will handle it after the loop |
| `return` in outer function | Exit the whole function | Return the first candidate |
| `return` in `forEach` callback | Exit **that element's callback**, does not exit `forEach` | Cannot be used to stop traversal |
| `throw` | Raise an error, unwind call stack to handler | Input data violates contract |

A common mistake:

~~~typescript
function wrongFirstPositive(values: readonly number[]): number | null {
  let chosen: number | null = null;

  values.forEach(value => {
    if (value > 0) {
      chosen = value;
      return; // Exits only this callback invocation.
    }
  });

  return chosen; // Returns the last positive number, not the first.
}
~~~

Given `[2, 3, 4]`, the result is `4`, not `2`. To find the first match, `find` or `for...of` expresses it accurately.

### 6.1. Early Stopping Can Be a Performance or Semantic Requirement

If evaluating a condition involves heavy I/O, stopping on the first match avoids needless calls. Even with pure conditions, semantic differences matter: if business logic requires the “first element,” traversing everything and overwriting the result is wrong.

### 6.2. Early Stopping Can Also Miss Errors

If the contract is **“all input data must be valid before reserving stock,”** stopping at the first eligible order can skip a schema-invalid record at the end of the list.

Distinguish two goals:

1. **Find the first valid candidate**: ineligible or invalid candidates may be skipped per policy.
2. **Validate the entire batch**: must check every record and apply an error-reporting policy before writing.

The same loop serving different goals leads to completely different implementations. Do not replace a batch validator with `find` just to make it shorter.

## 7. Choosing Array Methods by Contract

| API | Result | Stops Early? | Empty Case |
| --- | --- | --- | --- |
| `find(predicate)` | First matching element or `undefined` | Yes | `undefined` |
| `findIndex(predicate)` | First matching index or `-1` | Yes | `-1` |
| `some(predicate)` | Does at least one element match? | Yes, once found | `false` |
| `every(predicate)` | Do all elements satisfy condition? | Yes, on mismatch | `true` |
| `filter(predicate)` | Array of all matches, keeping input order | Not in the find-one sense | `[]` |
| `map(transform)` | Array of transformed elements | No | `[]` |
| `reduce(reducer, initial)` | One accumulated result | Visits all elements normally | Returns `initial` |
| `reduce(reducer)` | Accumulation without initial value | Visits normally | **Throws `TypeError`** |
| `forEach(callback)` | `undefined` | Cannot `break` | Never calls callback |
| `for...of` | Controlled by loop body | Can `break`/`return` | Never enters body |

This table assumes ordinary callbacks that do not throw; sparse-array operations have special rules and require checking the data contract. If a callback has side effects, **how many times it is invoked** is part of the behavior that must be preserved.

### 7.1. `find` Fits When You Need the First Element

~~~typescript
const firstReady = candidates.find(
  order => order.status === "READY"
);
~~~

It does not sort by `createdAtEpochMs`, so “first” here remains **the first element in the provided array's order**. If the problem demands oldest-first priority, ensure the source is already sorted or sort a copy.

### 7.2. `filter()[0]` Is Not Always Equivalent to `find()`

~~~typescript
const firstA = values.find(predicate);
const firstB = values.filter(predicate)[0];
~~~

If `predicate` is pure, the array is stable, and only the first value matters, both can return the same value. However, `filter` normally calls `predicate` for **every element** and allocates a new array; `find` stops early. If `predicate` logs, increments counters, calls APIs, or reads mutable state, replacing one with the other can alter side effects and results.

Do not optimize “for brevity” by putting side effects inside predicates. First clarify which predicates are **pure decisions**.

### 7.3. `some` and `every` Ask Two Different Questions

~~~typescript
const hasInvalid = lines.some(line => line.quantity <= 0);
const allValid = lines.every(line => line.quantity > 0);
~~~

For non-empty arrays, `!hasInvalid` usually matches `allValid` under negated validity conditions. However, **for an empty array**:

~~~typescript
[].some(() => true);   // false
[].every(() => false); // true
~~~

`every` on an empty set is `true` by “no counterexample exists” (*vacuous truth*). If business rules require “the order has at least one line and all quantities are valid,” `every` alone **is not enough**.

### 7.4. `reduce` Is Not the Default Choice for Every Loop

~~~typescript
const sum = [2, 3, 4].reduce((acc, value) => acc + value, 0);
// 9
~~~

`reduce` works well for folds with a clear accumulator. Yet a `reduce` combining condition checks, database updates, early exit, and external state mutation is usually harder to read than a `for...of` loop with named steps.

Example of what *not* to use for finding the first element when side effects exist:

~~~typescript
const selected = candidates.reduce<OrderCandidate | null>(
  (found, candidate) => {
    if (found !== null) return found;
    return candidate.status === "READY" ? candidate : null;
  },
  null
);
~~~

This yields the first eligible candidate in input order, yet still runs the reducer callback over every remaining element even if the body simply returns `found`. For large arrays or expensive predicates, `find`/`for...of` is clearer. With side effects, the difference matters even more.

## 8. Empty Data: Define Business Meaning First

A dataset can be in several distinct states:

1. **Missing list** (for example, missing JSON field, `undefined`).
2. **Valid empty list** (`[]`).
3. **Non-empty list with no eligible candidate**.
4. **Non-empty list with one or more schema-invalid records**.
5. **Failed to load the list** due to database/API error.

These five cases **are not necessarily equivalent**.

### 8.1. Having No Order to Process Can Be a Normal Result

Per the example contract:

~~~typescript
function selectFirstReady(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  const first = candidates.find(
    order => order.status === "READY"
  );

  return first ?? null;
}
~~~

This function illustrates only not-found semantics: `[]` returns `null`, not an error. It does not yet handle priority ordering or full line-item validation; those are completed below.

### 8.2. `every` on an Empty List Can Hide a Nonsensical Order

~~~typescript
function allQuantitiesPositive(lines: readonly OrderLine[]): boolean {
  return lines.every(
    line => Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
  );
}

allQuantitiesPositive([]); // true
~~~

If an order must contain **at least one line**, fix the contract:

~~~typescript
function hasValidLines(lines: readonly OrderLine[]): boolean {
  return lines.length > 0 &&
    lines.every(line =>
      Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
    );
}
~~~

Conversely, in a problem meaning “all error checks passed,” an empty list of checks might be acceptable. Do not force `every([])` to become `false` everywhere; base it on business meaning.

### 8.3. `reduce` Without an Initial Value Throws When Empty

~~~typescript
const totals: number[] = [];

// totals.reduce((a, b) => a + b); // TypeError

const sumVnd = totals.reduce(
  (sum, item) => sum + item,
  0
); // 0
~~~

`0` is a suitable identity for addition **if** the problem defines the sum of an empty list as 0. However, a report asking for the “minimum transaction price” does not necessarily have a default value of 0:

~~~typescript
function minimumOrNull(values: readonly number[]): number | null {
  if (values.length === 0) return null;
  return Math.min(...values);
}
~~~

For very large datasets, spreading the whole array into one call can hit argument-count limits; use a loop with an explicit accumulator instead. The snippet above only illustrates **defining the empty result**, not a formula for arbitrary scales.

### 8.4. Do Not Silently Turn Data-Loading Errors Into Empty Lists

~~~typescript
// Dangerous if an API failure is treated as having zero orders:
try {
  return await repository.loadCandidates();
} catch {
  return [];
}
~~~

If the reality is **the service could not read the database**, returning `[]` tricks the worker into thinking there is no work and possibly reporting false success. Distinguish “no records” from “failed to load data” via error contracts, retries, or explicit status types.

## 9. Better Design: Separate Candidate Selection from Reservation

First build a **pure selection function** that does not call the repository and does not mutate inputs.

~~~typescript
function hasValidLines(
  lines: readonly OrderLine[]
): boolean {
  return lines.length > 0 &&
    lines.every(line =>
      Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
    );
}

function compareCandidate(
  a: OrderCandidate,
  b: OrderCandidate
): number {
  const byTime = a.createdAtEpochMs - b.createdAtEpochMs;
  if (byTime !== 0) return byTime;
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

function selectCandidate(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  const ordered = [...candidates].sort(compareCandidate);

  for (const candidate of ordered) {
    if (candidate.status !== "READY") continue;
    if (!hasValidLines(candidate.lines)) continue;

    return candidate; // Stops at the first valid candidate.
  }

  return null;
}
~~~

These snippets assume `id` is a valid string, `createdAtEpochMs` is a finite number, and `lines` matches the schema. In real applications, **validate data at input boundaries** before calling the function. If candidates contain sensitive or mutable nested objects, copying the outer array does not guarantee deep immutability; here the function is read-only so it does not mutate nested objects.

Improvements:

- `[...candidates]` avoids letting `sort` alter the original array's order.
- The comparator makes **priority order and tie-breaker** explicit.
- `hasValidLines` clearly handles **empty arrays** and invalid quantities.
- `continue` skips ineligible candidates.
- `return` exits immediately at the **first candidate**.
- No business side effects occur while evaluating conditions.

### 9.1. Placing the Reservation Command After Selection

~~~typescript
async function reserveNextOrder(
  candidates: readonly OrderCandidate[],
  inventory: InventoryReservation
): Promise<string | null> {
  const selected = selectCandidate(candidates);
  if (selected === null) {
    return null;
  }

  await inventory.reserve(selected.id);
  return selected.id;
}
~~~

This function satisfies the assumed contract: **tries reserving only one order**; writes nothing if none qualify; if `reserve` fails, the error propagates and **the next candidate is not tried**.

This is still only an example of **side-effect placement**. In real execution, multiple workers picking the same order and reserving concurrently must be prevented via **transactions, locks, optimistic concurrency, or idempotency** at the persistence/inventory boundary.

### 9.2. Before-and-After Flow Diagram

~~~mermaid
flowchart LR
    A["Candidate list"] --> B["Copy / deterministic sort"]
    B --> C["Traverse and check purely"]
    C --> D{"Found an order?"}
    D -->|"No"| N["Return null<br/>do not write"]
    D -->|"Yes"| E["reserve(selected.id)<br/>once"]
    E --> F["Return ID on success"]
    E -->|"Error"| G["Propagate error<br/>no automatic fallback"]
~~~

The diagram illustrates the boundary between the **selection query** and the **reservation command**. There is no need to split into multiple services or microservices if a few well-named functions suffice.

## 10. A Small Change That Can Alter Behavior: Validation Order

In the new version, `selectCandidate` skips candidates with invalid line items. That matches the example contract “pick an eligible order,” yet **does not** fit every problem.

Suppose the system must ensure **every record in the batch is schema-valid** before executing any write command. Then a separate validation step is needed:

~~~typescript
function assertCandidateBatchWellFormed(
  candidates: readonly OrderCandidate[]
): void {
  for (const candidate of candidates) {
    if (!Number.isFinite(candidate.createdAtEpochMs)) {
      throw new Error("Invalid creation time");
    }

    if (!candidate.id) {
      throw new Error("Missing order ID");
    }

    if (!Array.isArray(candidate.lines)) {
      throw new Error("Missing order lines");
    }
  }
}
~~~

This is only minimal schema checking for the illustrative data. If all quantities, statuses, or duplicate IDs must be checked per contract, add them. The core idea is **separating malformed-data errors from valid candidates that simply fail business eligibility**.

### 10.1. Validating Everything vs. Finding the First Match Have Different Goals

~~~typescript
function validateThenSelect(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  assertCandidateBatchWellFormed(candidates);
  return selectCandidate(candidates);
}
~~~

Now a schema-invalid record at the end of the batch throws an error **before selection**. That is right **only when business requirements specify it**. If the flow allows skipping individual bad records and logging them for later handling, this approach is unsuitable.

You cannot claim every loop-to-pipeline refactor preserves behavior if **error-detection timing, validation order, and side-effect timing** change.

## 11. `forEach` with `async/await`: A Common Trap

Consider:

~~~typescript
async function notifyOrdersWrong(
  orderIds: readonly string[],
  notify: (orderId: string) => Promise<void>
): Promise<void> {
  orderIds.forEach(async id => {
    await notify(id);
  });
  // The function does not wait for callback Promises to settle.
}
~~~

`forEach` ignores the callback's Promise. The outer function can complete while notifications are still running. Callback exceptions/rejections also do not flow along the error path callers expect from `notifyOrdersWrong`.

### 11.1. When Sequential Execution Is Needed

~~~typescript
async function notifyOrdersSequentially(
  orderIds: readonly string[],
  notify: (orderId: string) => Promise<void>
): Promise<void> {
  for (const id of orderIds) {
    await notify(id);
  }
}
~~~

Contract for this example: **wait for the current notification to succeed before starting the next**; if one fails, stop there and propagate the error. This can matter for ordering or API rate limits.

### 11.2. When Concurrent Execution Is Acceptable

~~~typescript
async function notifyOrdersConcurrently(
  orderIds: readonly string[],
  notify: (orderId: string) => Promise<void>
): Promise<void> {
  await Promise.all(orderIds.map(id => notify(id)));
}
~~~

Tasks start without waiting for each previous one. `Promise.all` returns results in **input order** on success, yet **does not** guarantee side effects finish in that order.

When one Promise fails, `Promise.all` rejects; other tasks **are not automatically canceled** and may continue causing side effects. If the workflow must halt all operations on failure, design cancellation/compensation or avoid running concurrently.

### 11.3. When You Need to Attempt Everything and Collect Errors

Consider `Promise.allSettled` or a loop collecting per-item outcomes if the contract is **attempt every element**, even when some fail. However, do not replace `for...of await` with `Promise.allSettled` just for speed; the two differ in ordering, error scope, and executed side-effect count.

### 11.4. Asynchronous Strategy Selection Table

| Requirement | Appropriate Approach | Notes |
| --- | --- | --- |
| Pick one candidate and reserve stock | `selectCandidate` + single `await reserve` | Never starts multiple commands |
| Send multiple notifications in strict order | `for...of` + `await` | Stops on error per contract |
| Independent tasks, parallelism allowed | `Promise.all` with concurrency cap if needed | Completion order is unguaranteed |
| Try all and record each result | `allSettled` or loop recording per-item outcomes | Classify errors, avoid swallowing exceptions |
| Find first candidate with an async check | `for...of` + `await predicate` | `Array.find` does not await async predicates |
| Query async iterator/stream | `for await...of` with resource cleanup | Check cursor lifecycle |

`Array.find(async item => ...)` **does not await** the predicate's Promise; a Promise is a truthy object, so it can return the wrong result on the very first element. For early-stopping searches with async checks, use an explicit `for...of` loop with `await`.

## 12. Early Stopping in Flows with Side Effects

Sometimes “stop at the first element” is not enough. You must specify **whether stopping happens before or after side effects occur**.

Example trying candidates until one can reserve stock:

~~~typescript
async function tryReserveFirstAvailable(
  candidates: readonly OrderCandidate[],
  reserve: (orderId: string) => Promise<boolean>
): Promise<string | null> {
  for (const candidate of [...candidates].sort(compareCandidate)) {
    if (candidate.status !== "READY") continue;
    if (!hasValidLines(candidate.lines)) continue;

    const accepted = await reserve(candidate.id);
    if (accepted) {
      return candidate.id;
    }
  }
  return null;
}
~~~

**This function has a different contract from `reserveNextOrder`.** It can attempt reservations for multiple candidates until one succeeds. This is only valid if:

- `reserve` returns `false` when **no write occurred** and trying another candidate is permitted.
- Returning `false` leaves no partial reservation behind.
- Errors are not silently converted to `false` when actual state is unknown.
- Retries or repeated calls still protect idempotency.
- Business policy genuinely permits fallback.

If `reserve` times out after the database already committed and the caller falls back to the next order, there is a risk **two orders get reserved**. Therefore, do not use `catch { continue; }` to “make the system more fault-tolerant” when a side effect's outcome is uncertain.

### 12.1. Early Stopping and Atomicity Are Different

Early stopping prevents **intentionally** invoking the next side effect, but does not guarantee a called side effect happened exactly once. If multiple workers pick the same order or retry after timeouts, use unique constraints, locks, or idempotency keys at the proper boundary.

### 12.2. Query First, Command Second

Keeping `selectCandidate` separate from `reserveNextOrder` also enables previewing “which order would be picked?” without accidentally reserving stock. This applies the **Separate Query from Modifier** principle without requiring a two-database CQRS architecture.

## 13. Mutating During Iteration: Another Ordering Bug

A loop can modify the exact collection it is iterating over:

~~~typescript
const values = [1, 2, 3, 4];

for (let i = 0; i < values.length; i++) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1);
  }
}

// After examples like this, elements can be skipped
// if elements to remove are adjacent.
~~~

A clearer example:

~~~typescript
const statuses = ["DONE", "DONE", "PENDING"];

for (let i = 0; i < statuses.length; i++) {
  if (statuses[i] === "DONE") {
    statuses.splice(i, 1);
  }
}

// statuses remains ["DONE", "PENDING"], even though all "DONE" were targeted.
~~~

When `splice` removes an element, subsequent elements shift left while `i` still increments. Result: the next element can be skipped.

### 13.1. When the Goal Is Creating a New List

~~~typescript
const statuses = ["DONE", "DONE", "PENDING"];
const pending = statuses.filter(status => status !== "DONE");

// pending = ["PENDING"]
// statuses is unchanged.
~~~

This fits when **allocating a new array is allowed** and traversal is pure filtering. It does not automatically replace side-effecting logic like “delete a database record” or “emit an event per removed item,” as those actions have their own contracts and errors.

### 13.2. When In-Place Collection Mutation Is Required

You can iterate indices backward where appropriate, or use data structures/iterator APIs supporting safe removal. However, specify clearly:

- Does the caller hold the same array reference and expect it mutated?
- Must the order of remaining elements be preserved?
- Are observers/events emitted as each element is removed?
- If a step fails midway, is the remaining state valid?

There is no “one loop trick” applicable across Array, Map, Set, streams, and database cursors.

## 14. Iterators, Streams, and Early Stopping Before Resource Release

For in-memory arrays, `break` is usually simple. For **database cursors, file streams, message subscriptions, or async iterators**, early exit also involves **resource lifecycles**.

Conceptual example:

~~~typescript
async function findFirstValidFromStream(
  stream: AsyncIterable<OrderCandidate>
): Promise<OrderCandidate | null> {
  for await (const candidate of stream) {
    if (candidate.status === "READY" &&
        hasValidLines(candidate.lines)) {
      return candidate;
    }
  }
  return null;
}
~~~

When `for await...of` stops early, JavaScript invokes iterator closing via `return()` if the iterator defines it. Yet whether **database connections close, locks release, or subscriptions unsubscribe properly** still depends on the source's implementation.

For critical resources, the contract may require explicit `try/finally` and `close`/`release` calls:

~~~typescript
async function inspectWithCursor(
  cursor: {
    rows: AsyncIterable<OrderCandidate>;
    close(): Promise<void>;
  }
): Promise<OrderCandidate | null> {
  try {
    for await (const candidate of cursor.rows) {
      if (candidate.status === "READY" &&
          hasValidLines(candidate.lines)) {
        return candidate;
      }
    }
    return null;
  } finally {
    await cursor.close();
  }
}
~~~

This pattern declares the intent to **always attempt closing the cursor** on success, natural completion, or error. If `close` itself fails, how it masks or combines with the original error must follow library/system conventions. Never assume `break` alone releases all external resources.

## 15. Event-Processing Loops: Distinguishing “Inspected” from “Committed”

Suppose a worker reads 100 messages and calls an API per message. A counter `processedCount++` inside the loop could be incremented:

- Before calling the API.
- After the API returns.
- After the database commits.
- After the message is acknowledged.

These four positions carry different meanings. A short loop can cause reporting bugs if **“processed” is interpreted as “committed”** while code increments the count before success.

Example:

~~~typescript
async function processBatch(
  messages: readonly Message[],
  handler: (message: Message) => Promise<void>
): Promise<number> {
  let completed = 0;

  for (const message of messages) {
    await handler(message);
    completed++;
  }

  return completed;
}
~~~

In this example, `completed` counts how many `handler` calls **resolved** before any error. If `handler` returns success while commit happens asynchronously elsewhere, `completed` still does not guarantee how many messages committed. The handler's contract must be defined.

### 15.1. Do Not Use a Shared Accumulator When Converting to Parallel Map

~~~typescript
let completed = 0;

await Promise.all(messages.map(async message => {
  await handler(message);
  completed++;
}));
~~~

Inside a single JavaScript event loop, a simple variable increment after `await` does not lose updates to data races across threads, yet **increment order and state when one Promise rejects** differ. When `Promise.all` rejects, other tasks may keep finishing and increment the variable **after the caller already caught the error**. Thus, this is not a semantics-preserving transform of a sequential loop.

When per-message outcomes matter, collect explicit identified results (`fulfilled`/`rejected`) per contract rather than relying on a mutable shared variable and completion timing.

### 15.2. “Exactly Once” Does Not Come from a Loop

If a worker restarts between processing and ack, the message may be redelivered. No `for` or `reduce` form can guarantee a side effect runs only once. You need idempotency, transactions/outbox, unique locks, or system-appropriate mechanisms.

## 16. Testing Ordering with Intentionally Unsorted Data

A good test **does not** feed an array already in target order, because a buggy implementation picking “the first element” would still pass.

~~~typescript
describe("selectCandidate", () => {
  const ready = (
    id: string,
    createdAtEpochMs: number
  ): OrderCandidate => ({
    id,
    createdAtEpochMs,
    status: "READY",
    lines: [{ sku: "SKU-1", quantity: 1 }]
  });

  it("selects the earliest ready order, not the first input", () => {
    const input = [
      ready("order-late", 300),
      ready("order-early", 100),
      ready("order-middle", 200)
    ];

    expect(selectCandidate(input)?.id).toBe("order-early");
  });

  it("uses ID to break equal-time ties", () => {
    const input = [
      ready("order-B", 100),
      ready("order-A", 100)
    ];

    expect(selectCandidate(input)?.id).toBe("order-A");
  });
});
~~~

These tests explicitly verify business ordering and tie-breakers rather than assuming a database returns pre-sorted rows.

### 16.1. Test Proving the Input Array Is Not Sorted in Place

~~~typescript
it("does not mutate caller array order", () => {
  const input: OrderCandidate[] = [
    {
      id: "later",
      createdAtEpochMs: 200,
      status: "READY",
      lines: [{ sku: "P-1", quantity: 1 }]
    },
    {
      id: "earlier",
      createdAtEpochMs: 100,
      status: "READY",
      lines: [{ sku: "P-2", quantity: 1 }]
    }
  ];

  const originalIds = input.map(order => order.id);

  expect(selectCandidate(input)?.id).toBe("earlier");
  expect(input.map(order => order.id)).toEqual(originalIds);
});
~~~

Checking IDs remain in order proves **the array was not reordered** in the example. If guaranteeing child objects are untouched is also required, freeze data in tests or take deep snapshots, avoiding the assumption that a shallow copy protects nested fields.

## 17. Testing Early Stopping and Invocation Counts

### 17.1. Stopping at the First Valid Candidate

~~~typescript
it("skips invalid candidates and returns the first valid one", () => {
  const input: OrderCandidate[] = [
    {
      id: "blocked",
      createdAtEpochMs: 100,
      status: "BLOCKED",
      lines: [{ sku: "P-1", quantity: 1 }]
    },
    {
      id: "empty",
      createdAtEpochMs: 200,
      status: "READY",
      lines: []
    },
    {
      id: "eligible",
      createdAtEpochMs: 300,
      status: "READY",
      lines: [{ sku: "P-2", quantity: 2 }]
    },
    {
      id: "later",
      createdAtEpochMs: 400,
      status: "READY",
      lines: [{ sku: "P-3", quantity: 1 }]
    }
  ];

  expect(selectCandidate(input)?.id).toBe("eligible");
});
~~~

For pure functions, checking the selected value is necessary; to prove **later elements are not inspected** in an algorithm with expensive predicates or side effects, design a predicate test seam or a controlled generator. Do not add spies inside production logic just to count iterations if external contracts do not depend on that detail.

### 17.2. Test Generator Throwing If Read Beyond First Match

~~~typescript
function* stopSensitiveValues(): Generator<number> {
  yield 5;
  throw new Error("Read beyond first match");
}

function firstGreaterThanZero(values: Iterable<number>): number | null {
  for (const value of values) {
    if (value > 0) return value;
  }
  return null;
}

it("does not read later iterable elements after first match", () => {
  expect(firstGreaterThanZero(stopSensitiveValues())).toBe(5);
});
~~~

This test proves **early stopping has observable meaning for lazy iterables**. On arrays, pure predicates may show no return-value difference, whereas for streams or expensive data, early stopping is an important contract.

### 17.3. Do Not Treat Callback Invocation Count as Always Contractual

In a pure summation function, protecting the output and edge cases is enough; you do not need to lock down how many times the reducer is called unless performance/lifecycle requires it. Over-coupled implementation tests can block valid refactorings. Test call counts only when **genuinely required**, such as reserving exactly once or not calling an API after finding a match.

## 18. Testing Side Effects and Failure Paths

### 18.1. Reserve Only One Order After Selection

~~~typescript
describe("reserveNextOrder", () => {
  const ready = (
    id: string,
    createdAtEpochMs: number
  ): OrderCandidate => ({
    id,
    createdAtEpochMs,
    status: "READY",
    lines: [{ sku: "P-1", quantity: 1 }]
  });

  it("reserves only the highest-priority eligible order", async () => {
    const reserve = jest.fn().mockResolvedValue(undefined);

    await expect(reserveNextOrder(
      [ready("late", 300), ready("early", 100)],
      { reserve }
    )).resolves.toBe("early");

    expect(reserve).toHaveBeenCalledTimes(1);
    expect(reserve).toHaveBeenCalledWith("early");
  });

  it("does not reserve anything when no candidate exists", async () => {
    const reserve = jest.fn().mockResolvedValue(undefined);

    await expect(reserveNextOrder([], { reserve }))
      .resolves.toBeNull();
    expect(reserve).not.toHaveBeenCalled();
  });

  it("propagates a reservation failure without fallback", async () => {
    const reserve = jest.fn().mockRejectedValue(
      new Error("Inventory unavailable")
    );

    await expect(reserveNextOrder(
      [ready("first", 100), ready("second", 200)],
      { reserve }
    )).rejects.toThrow("Inventory unavailable");

    expect(reserve).toHaveBeenCalledTimes(1);
    expect(reserve).toHaveBeenCalledWith("first");
  });
});
~~~

This suite guards **the example's contract**: one reservation attempt, no fallback on error. If a real system must try the next candidate after an error *guaranteed not to have written*, update both the contract and tests. Never turn every exception into a retry/fallback trigger when side-effect state is uncertain.

### 18.2. Testing Empty vs. No Eligible Candidate

~~~typescript
it("returns null for nonempty list with no eligible order", () => {
  const input: OrderCandidate[] = [{
    id: "blocked",
    createdAtEpochMs: 100,
    status: "BLOCKED",
    lines: [{ sku: "P-1", quantity: 1 }]
  }];

  expect(selectCandidate(input)).toBeNull();
});
~~~

Under the current contract, both an empty list and a list full of ineligible orders return `null`. If callers need to distinguish “no data” from “data existed but was blocked,” use a tagged **result type** or return extra statistics rather than overloading `null`.

### 18.3. Testing Empty Data at the Line-Item Level

~~~typescript
describe("hasValidLines", () => {
  it("rejects empty lines", () => {
    expect(hasValidLines([])).toBe(false);
  });

  it("requires positive safe integers", () => {
    expect(hasValidLines([
      { sku: "P-1", quantity: 2 },
      { sku: "P-2", quantity: 1 }
    ])).toBe(true);

    expect(hasValidLines([
      { sku: "P-1", quantity: 0 }
    ])).toBe(false);

    expect(hasValidLines([
      { sku: "P-1", quantity: Number.NaN }
    ])).toBe(false);
  });
});
~~~

These tests clarify “empty is invalid” **specifically where an order must contain at least one line**, not as a rule that every `every([])` must return false.

## 19. Testing Asynchrony with Controlled Promises

Sometimes you need to distinguish:

- Outer function returning before side effects finish.
- Tasks invoked concurrently yet finishing out of order.
- When one task fails, whether other tasks continue running.

Use controlled Promises instead of arbitrary waits:

~~~typescript
function makeGate() {
  let open!: () => void;
  const wait = new Promise<void>(resolve => {
    open = resolve;
  });
  return { wait, open };
}

it("sequential loop waits before starting the next task", async () => {
  const first = makeGate();
  const calls: string[] = [];

  const notify = async (id: string): Promise<void> => {
    calls.push("start:" + id);
    if (id === "A") await first.wait;
    calls.push("done:" + id);
  };

  const running = notifyOrdersSequentially(["A", "B"], notify);
  expect(calls).toEqual(["start:A"]);

  first.open();
  await running;
  expect(calls).toEqual([
    "start:A", "done:A", "start:B", "done:B"
  ]);
});
~~~

This test proves the **sequential** contract of `for...of await` without using `setTimeout` or depending on test-machine speed.

### 19.1. What `Promise.all` Guarantees and Does Not Guarantee

~~~typescript
const results = await Promise.all([
  Promise.resolve("first"),
  Promise.resolve("second")
]);
// results preserves ["first", "second"] order.
~~~

That says nothing about completion order of network operations. When side effects have order significance—writing transaction logs, sending emails, or updating the same resource—switching to `Promise.all` needs dedicated tests and potentially concurrency bounds.

### 19.2. Do Not Use Fixed Delays to Prove Ordering

Tests like “wait 100 ms then assert” are flaky and fail to cover all execution schedules. Controlled promises/gates cleanly create key interleavings, though they do not replace real database/queue concurrency testing.

## 20. When Is a Loop with Side Effects Valid?

A loop used to execute multiple commands is not inherently bad. For example, a worker processing items sequentially and recording state after each success:

~~~typescript
async function saveEachInOrder(
  items: readonly OrderCandidate[],
  save: (orderId: string) => Promise<void>
): Promise<void> {
  for (const item of items) {
    await save(item.id);
  }
}
~~~

This function has **one clear responsibility**: executing save commands sequentially. Side effects are its explicit purpose, not accidental. Additional things to specify for production:

- If one item fails, stop or continue?
- Do earlier saved items need rollback?
- Are retries and idempotency keys used?
- Does input order vs. priority order matter?
- Must per-item error results be recorded?

**Keeping an explicit loop** is sometimes the most maintainable choice; not every loop needs converting into a `map/filter/reduce` chain.

## 21. When Should a Loop Be Replaced by a Pipeline?

A pipeline helps when each step is **pure, named, and independent**:

~~~typescript
function eligibleOrderIds(
  candidates: readonly OrderCandidate[]
): string[] {
  return [...candidates]
    .filter(candidate =>
      candidate.status === "READY" &&
      hasValidLines(candidate.lines)
    )
    .sort(compareCandidate)
    .map(candidate => candidate.id);
}
~~~

This function **collects all eligible IDs** in priority order. It differs from `selectCandidate` because it does not stop after the first element and builds a complete result array. If callers need the list for display, that can be a great contract. If callers only need one order to reserve stock, a pipeline traversing everything adds extra cost and can obscure the early-stopping requirement.

### 21.1. A Readable Pipeline When Data and Intent Are Clear

- `filter`: exclude ineligible elements.
- `sort` on a copy: establish priority order.
- `map`: extract IDs.

### 21.2. A Confusing Pipeline When Mutations Mix Into Callbacks

~~~typescript
const ids = candidates
  .filter(candidate => {
    audit(candidate.id); // Side effect.
    return candidate.status === "READY";
  })
  .map(candidate => {
    reserveImmediately(candidate.id); // Side effect, possibly async.
    return candidate.id;
  });
~~~

This is a suspect design: an ID-selection query is mixed with auditing and inventory reservation. If `reserveImmediately` is async and unawaited, the resulting `ids` do not tell whether reservations succeeded. Separate computation steps from execution steps with explicit contracts.

### 21.3. Balancing Performance and Readability

With millions of elements, `[...candidates].sort` incurs time and memory cost. You can find the highest-priority candidate in a **single O(n) pass** without sorting everything when a sorted list is unnecessary. Still, changing algorithms can affect tie-breaking, invalid-element checking, and side-effect call counts; verify semantics with tests first.

A pure single-pass version:

~~~typescript
function selectCandidateOnePass(
  candidates: readonly OrderCandidate[]
): OrderCandidate | null {
  let selected: OrderCandidate | null = null;

  for (const candidate of candidates) {
    if (candidate.status !== "READY") continue;
    if (!hasValidLines(candidate.lines)) continue;

    if (selected === null ||
        compareCandidate(candidate, selected) < 0) {
      selected = candidate;
    }
  }

  return selected;
}
~~~

Given validated inputs and a total-order comparator as in the example, this picks the same candidate as copy + sort. However, it **must scan everything** to find the minimum; it cannot stop at the first input element because input is not guaranteed pre-sorted. Hence **early stopping and finding the minimum over unsorted data are two different requirements**.

## 22. Loops, Streams, and Paginated Data

When data does not reside in a single array, the ordering contract must be handled at the source.

Suppose SQL returns pages of 100 orders, yet each page sorts only by `createdAtEpochMs` and records with identical timestamps lack a tie-breaker. Between pages, new orders may be inserted, causing duplicates or skipped items under offset pagination.

Questions to verify:

- Does `ORDER BY` include a stable tie-breaker key?
- Are results read from a consistent database snapshot?
- Is keyset pagination or a guaranteed cursor mechanism needed?
- Does the loop fetch only the first page and conclude “no candidate” when later pages hold matches?
- Are page-loading errors turned into “end of data”?
- On early `break`, are cursors/transactions released?

A tidy `for...of` cannot compensate for a missing **input data contract**. When order is a business obligation, establish it from persistence/query through selection.

## 23. Relationship to Code Smells in the Module

| Code Smell | Relationship to Confusing Loops | Direction to Investigate |
| --- | --- | --- |
| **Long Method** | One loop filters, computes fees, reserves stock, sends emails, and handles errors | Are multiple steps changing for different reasons? |
| **Large Class** | One service owns all batch loops, policies, and transactions | Can responsibilities be split by use case / port? |
| **Duplicate Code** | Multiple workers duplicate filtering, prioritization, and empty-handling logic | Is it truly the same policy, or different versions/flows? |
| **Feature Envy** | A loop deeply inspects order state to make decisions instead of an order/domain policy | Who owns invariants and eligibility? |
| **Shotgun Surgery** | Changing one selection rule forces editing many scattered loops | Is there a shared policy source that should be centralized? |
| **Mutable Data** | A loop mutates the iterated array or updates shared variables in callbacks | Are there alias leaks, scoping errors, or async interleavings? |
| **Repeated Conditionals** | Multiple loops repeat the same `if (status...)` checks | Shared business knowledge or merely the same discriminator? |

### 23.1. A Long Loop Is Not Automatically a Long Method

An algorithm with many steps and variables yet **a single responsibility**, clearly tested, can be reasonable. A stronger smell is a loop both selecting orders and mutating multiple external systems for unrelated reasons to change.

### 23.2. Do Not Centralize Everything Into One Class Just to Remove Duplication

If each worker has different priority-ordering rules, a `GeneralBatchProcessor` with dozens of flags can be the **wrong abstraction**. If multiple workers genuinely share **the exact same selection policy**, sharing pure `selectCandidate` reduces Duplicate Code and Shotgun Surgery.

### 23.3. Mutable-Data Bugs Sometimes Originate Outside the Loop

The loop itself may be right while another component mutates the input concurrently, or an API returns records missing fields causing different behavior. Trace data from its origin rather than blaming `for` syntax for every bug.

## 24. Diagnostic Sheet for a Real Ticket

Suppose a ticket states:

> “The worker must prioritize the oldest `READY` order and never reserve two orders in one run. When no candidate exists, report no work without throwing. After an inventory timeout, never silently try another order because we do not know whether the previous reservation succeeded.”

Evidence table:

| Field | What to Verify |
| --- | --- |
| Data source | Query loading candidates, ordering, pagination, snapshot |
| Eligibility conditions | `READY` status, has line items, positive quantities |
| Ordering | Ascending `createdAtEpochMs`, ID tie-breaker |
| Early stop | After selecting one candidate |
| Side effect | Single `reserve(selected.id)` call |
| Empty | `null`, do not call `reserve` |
| Failure | `reserve` timeout must be reported; no automatic fallback |
| Concurrency | Unique reservation / idempotency when multiple workers pick concurrently |
| Legacy behavior to guard | Valid rules, active outputs/signatures |
| Tests | Unsorted input, tie, empty, invalid line, reserve once, failure |
| Supporting metrics | Double-reservation errors, inventory request counts, processing time |
| Refactoring | Pure selection function + explicit command; no unrequested transaction changes |

An evidence-backed conclusion:

> “The current loop sorts the array in place and uses `forEach(async)`, so it neither awaits nor stops after the first reservation. That can mutate caller data, return prematurely, and reserve multiple orders. Separate deterministic candidate selection from a single reserve command; add tests for empty, ties, early exit, and timeout errors. Cross-worker deduplication must be verified at persistence.”

Such a conclusion is far more concrete than “`forEach` is bad, switch to `reduce`.”

## 25. Safe Refactoring Process

### Step 1 — Document the Contract Before Changing the Loop

Identify the goal: find one candidate, list all candidates, aggregate, update all, or stop on error. Write down answers to the four questions: **order, early exit, side effects, empty data**.

### Step 2 — Trace Data and Callers

Verify database ordering, possibility of missing records, mutable data, and output consumers. If external APIs/queues are involved, verify versions and historical requirements.

### Step 3 — Write Characterization Tests

Use intentionally **unsorted** inputs, ties, skipped items, empty inputs, invalid items, errors at start/end, and side effects with controlled Promises. If old code has a bug, document it as a bug to fix with clear acceptance criteria.

### Step 4 — Extract Pure Conditions First

Move eligibility and comparators into small named functions. Keep side effects in an explicit step. Do not change timeout handling or commit order just to “reduce line count.”

### Step 5 — Choose the Right Control Structure

- `find` if already ordered and needing the first element with a synchronous predicate.
- `some`/`every` for existential/universal checks, along with an empty-list contract.
- `for...of` if `break`/`continue`, sequential async, or explicit side effects are needed.
- `filter/map` for building new collections from pure data.
- `reduce` for accumulations with a clear identity.
- A single min/max scan if optimizing without sorting everything is needed.

### Step 6 — Check Side Effects and Concurrency

Do not convert sequential code to `Promise.all` if order matters. Do not swallow write errors; verify idempotency, transactions, and resource cleanup.

### Step 7 — Read the Diff and Re-Verify Contracts

Check empty/no-match results, write-port call counts, ordering, exceptions, input mutation, and historical data. Adapter/DB-level tests must verify what unit tests cannot see.

### Step 8 — Evaluate Improvement

The goal is not fewer loops or eliminating the word `for`, but making **which element is selected, when iteration exits, and which side effects are permitted** easier to understand.

## 26. Common Mistakes

### Mistake 1 — Replacing a Loop with a Chain for Brevity and Changing Stop Points

`find` stops early, `filter` scans everything; `reduce` has no normal `break`. Check how many times predicates run when side effects or lazy sources are involved.

### Mistake 2 — Using `forEach(async)` Thinking It Awaits

`forEach` ignores callback Promises. Choose `for...of await` or a Promise strategy with an explicit concurrency contract.

### Mistake 3 — Sorting a Caller-Shared Collection in Place

`sort` mutates the original array. Copy before sorting if input must be preserved, and ensure child objects are not mutated.

### Mistake 4 — Omitting Tie-Breakers

Two records with equal priority returned in different source orders can lead to different selections. Specify tie-breaking in the contract.

### Mistake 5 — Using `every` Alone to Ensure a Non-Empty List

`every([])` is `true`. If at least one line is required, check `length > 0` explicitly.

### Mistake 6 — Using `reduce` Without Initial Value on Possibly Empty Arrays

It throws `TypeError`. Add an initial value only when a valid business identity exists; do not default every min/max operation to 0.

### Mistake 7 — Treating Data-Loading Failures as Empty Lists

Returning `[]` on an API timeout can make a worker falsely report “no work.” Distinguish zero records from failed data reads.

### Mistake 8 — Mutating Input While Iterating and Skipping Elements

`splice` shifts indices and elements. Choose creating filtered data or a verified in-place removal algorithm.

### Mistake 9 — Converting Sequential Loops to `Promise.all` for Speed

Side effects finish out of order; when one Promise fails, others can keep running. Never treat this as a behavior-preserving refactor.

### Mistake 10 — Swallowing Side-Effect Errors and Trying the Next Element

A timeout after commit is not necessarily “nothing written.” Falling back unconditionally can double-reserve orders. Use classified results and idempotency.

### Mistake 11 — Assuming Early Stopping Solves Concurrency

Two independent workers can still pick the same order. Use atomic reservations/locks/idempotency at the authoritative write boundary.

### Mistake 12 — Forgetting to Close Streams/Cursors

Early stopping affects lifecycles. Check iterator cleanup and use `finally` when required by the source.

### Mistake 13 — Testing Only Pre-Sorted Inputs

An implementation grabbing the first input element passes even without enforcing priority policy. Tests must intentionally scramble input order and include ties.

### Mistake 14 — Creating Shared Helpers for Loops with Different Policies

Two syntactically similar loops may belong to flows with different stop, retry, and empty semantics. Do not merge them just to reduce apparent Duplicate Code.

## 27. Practice Exercises

### Exercise A — Uncommitted Ordering

A worker fetches a list from SQL without `ORDER BY` and calls `find(order => order.status === "READY")`. Requirement: pick the oldest order.

**Hint:** `find` only picks the first element in received order. Define priority order in the query or comparator, add a tie-breaker if needed, and test with reversed input.

### Exercise B — Using `forEach` Like `break`

~~~typescript
let first: number | null = null;
[2, 4, 6].forEach(x => {
  if (x > 0) {
    first = x;
    return;
  }
});
~~~

**Hint:** `first` ends up as 6, because callback `return` does not stop `forEach`. Choose `find` or an explicit loop.

### Exercise C — Async Search with `find`

~~~typescript
const first = orders.find(async order => {
  return await inventory.isAvailable(order.id);
});
~~~

**Hint:** `find` does not await async predicates; the returned Promise is truthy. For an ordered search with an async check, use `for...of` with `await`.

### Exercise D — Empty Data in Quantity Checks

~~~typescript
const valid = lines.every(line => line.quantity > 0);
~~~

Given `lines = []`, what is `valid`? If an order must have at least one line, how should it be fixed?

**Hint:** `true`; add `lines.length > 0` and positive-integer checks.

### Exercise E — `reduce` Without Initial Value

~~~typescript
const amounts: number[] = [];
const total = amounts.reduce((a, b) => a + b);
~~~

**Hint:** Throws `TypeError`. If an empty list's sum is defined as 0, pass initial value `0`. If business rules require at least one amount, explicitly reject empty input.

### Exercise F — Side Effect Before `break`

A loop calls `reserve(order.id)` for every order and only then checks whether the order qualifies before calling `break`.

**Hint:** It can reserve inventory for ineligible orders. Check eligibility before side effects, separating pure selection from the write command if the contract requires reserving exactly once.

### Exercise G — `Promise.all` and Order

Three emails must be sent in order A → B → C because later emails depend on earlier ones. Someone changes `for...of await` to `Promise.all`.

**Hint:** Does not preserve completion/side-effect order. Keep sequential execution or model dependencies explicitly.

### Exercise H — Mutating an Array During Iteration

A `for (let i = 0; i < xs.length; i++)` loop uses `splice(i, 1)` to remove matching elements; matching elements sit next to each other.

**Hint:** The element shifting into index `i` can be skipped. Use `filter` if creating a new array is allowed, or a verified in-place mutation technique.

### Exercise I — Side Effect Timeout

`reserve(first.id)` times out after sending the request. Code enters `catch` and tries `reserve(second.id)`.

**Hint:** The first request may have committed. Do not fall back when state is unknown; use idempotency/reconciliation and explicit error contracts.

### Exercise J — Counting Processed Items

A loop increments `processed++` before calling the handler. The handler fails on the third item.

**Hint:** `processed` may actually count **attempted** rather than **completed** items. Place variables and increments according to business meaning and test mid-batch failures.

### Exercise K — Early Stopping Skipping Data Validation

A batch requires every record to match the schema; code uses `find` to locate a matching record without inspecting the rest.

**Hint:** The contract requires validating everything before writing, so separate batch validation from selection. Early exit is valid only when skipping unchecked records is allowed.

### Exercise L — Large Data Source and Memory

With one million orders, code copies and sorts everything just to pick the oldest eligible order.

**Hint:** Use SQL `ORDER BY`/indexing per contract or a single-pass min scan with a tie-breaker. Still verify pagination, consistency, and invalid inputs before swapping algorithms.

## 28. Checklist Before Concluding Refactoring Is Complete

- [ ] I know the **loop's primary purpose**: find one, filter all, accumulate, or execute multiple commands.
- [ ] I confirmed **whether input order is guaranteed**.
- [ ] I defined priority ordering and **tie-breaking** where needed.
- [ ] I distinguished **start order** from **completion order** for async tasks.
- [ ] I know exactly where `break`, `continue`, and `return` take effect.
- [ ] I did not use `forEach(async)` expecting awaiting or early stopping.
- [ ] I did not use `find(async ...)` as a valid async search.
- [ ] I checked `some([])`, `every([])`, `find([])`, and `reduce([])` against business meaning.
- [ ] I did not silently equate **no data** with **data-loading failure**.
- [ ] I checked whether `sort` or nested property access mutates input.
- [ ] I know **which side effects are permitted** before and after stop points.
- [ ] I protected transactions/idempotency under retries and concurrent workers.
- [ ] I know whether failure paths permit **falling back to another element**.
- [ ] I checked stream/cursor lifecycles on early stopping.
- [ ] Tests cover **unsorted** inputs, ties, no-match, empty, and invalid data.
- [ ] Tests verify exact **write-port call counts** when contractual.
- [ ] I did not switch sequential execution to concurrent without behavioral approval.
- [ ] I did not build long pipelines with hidden side effects just to eliminate the word `for`.
- [ ] When optimizing, I preserved selection, error, and input-mutation contracts.
- [ ] I inspected callers, tests, and change history before merging similar-looking loops.
- [ ] Results are evaluated by **ease of reasoning, correctness, and maintenance cost**, not just line reduction.

## 29. Summary

**A confusing loop often hides four contracts: ordering, stopping points, side effects, and empty-data handling.** Missing just one contract when converting from `for...of` to `find`, `filter`, `reduce`, `forEach`, or `Promise.all` can cause software to pick the wrong element, skip data, return prematurely, or execute extra writes.

In the order-selection example, the evidence-backed solution is **defining priority order, separating eligibility into a pure decision, handling empty cases explicitly, and invoking `reserve` only in the command step**. Yet for batch validation, streams, parallel processing, or failure fallbacks, policies can differ and require dedicated tests. Refactor based on **usage flows, business contracts, real data, and test evidence**, rather than assuming shorter syntax automatically equals better design.
