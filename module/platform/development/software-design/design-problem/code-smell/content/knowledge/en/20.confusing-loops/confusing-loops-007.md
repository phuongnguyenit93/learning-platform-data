# Evaluating Allocation Cost and Changing Data Traversal Strategies

## Lesson Objectives

In the **Confusing Loops** chapter, a commonly proposed refactoring is replacing `for` or `while` with named transformations such as `filter`, `map`, and `reduce`; or going the opposite way, fusing multiple passes into a single loop. Either can make code clearer, yet they are **not always equivalent in performance, memory, or behavior**.

For example, three operations `filter → map → reduce` over an array can allocate two intermediate arrays, whereas a `for...of` loop can compute the result in one pass. In return, a loop combining too many responsibilities can be harder to read and easier to accidentally alter in processing order, stopping points, or side effects. With small datasets, allocation cost may be negligible; with large datasets or high-frequency flows, it can put pressure on the garbage collector (GC).

This lesson focuses on **evaluating allocation cost and changing data traversal strategies**. This is a core skill for spotting code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, and especially confusing loops. We use **context, tests, complexity analysis, measurements, and behavioral evidence** to choose appropriate refactorings, rather than assuming “functional is always better” or “one loop is always faster.”

After this lesson, you can:

- Distinguish **pass count**, **allocated objects/arrays**, **peak memory**, **GC cost**, and **algorithmic complexity**.
- Recognize confusing loops: deeply nested loops, hard-to-follow flag variables, mutating collections during iteration, ambiguous stop conditions, or transformation chains creating unnecessary intermediate data.
- Convert a `filter/map/reduce` pipeline into a single pass **when beneficial while preserving the contract**.
- Recognize when a new traversal strategy alters **ordering, element count, uniqueness, object references, error behavior, side effects, or early stopping**.
- Compare **multi-pass traversal**, **single-pass traversal**, **`Map`/`Set`**, **generators**, **iterators**, **streaming**, and **pushing queries down to the data source**.
- Design characterization tests, boundary tests, and controlled benchmarks before optimizing.
- Present a decision grounded in maintenance risk and performance rather than slogans or unrepresentative benchmarks.

## 1. Confusing Loops Are Not Only a Syntax Issue

A loop can become confusing because:

1. **Unclear purpose:** variables `i`, `j`, and multiple accumulators do not show what result is being built.
2. **Hard-to-trace state mutation order:** input data is mutated while iterating.
3. **Multiple mixed responsibilities:** filtering, validation, pricing, logging, and sending notifications inside one loop.
4. **Unconscious multi-pass traversal:** the same collection is scanned repeatedly for tasks that could happen together.
5. **Premature optimization:** one huge loop fuses every calculation, making code hard to read even though record counts are tiny.
6. **Hidden allocation costs:** every `map` or `filter` allocates a new collection of intermediate data.
7. **Semantic drift during refactoring:** missing that `some` short-circuits, `sort` mutates the original array, or `Set` drops duplicates.

It is important to **distinguish a readability smell from a performance issue**. A readable pipeline may use reasonable memory with no practical bottleneck; a single `for` loop may be slow because it queries the database per element. Fewer lines or fewer loops alone cannot establish quality.

### Three Questions to Answer Before Changing

- **What is the behavioral contract?** Which elements are included, in what order, are duplicates kept, when may it error or stop?
- **Where is the cost?** CPU, allocation count, peak heap, I/O queries, network latency, or GC pressure?
- **What change is verifiable?** Do we have representative benchmarks and tests protecting all relevant behaviors?

## 2. Understanding “Allocation Cost” Properly

**Allocation** means creating new storage space for data, such as arrays from `filter`, arrays from `map`, result objects, `Map`, `Set`, closures, or internal structures. However, not every allocation is bad, and exact byte counts cannot be inferred from line count alone.

In JavaScript/TypeScript, for instance:

```ts
const eligible = enrollments.filter(isEligible);
const amounts = eligible.map(item => item.paidAmountVnd);
const total = amounts.reduce((sum, amount) => sum + amount, 0);
```

Regarding API semantics:

- `filter` allocates **a new result array**.
- `map` allocates **a new result array**.
- `reduce` computes one aggregated value and **does not allocate a result array**.
- Callbacks may execute many times; engines can optimize execution cost, yet you should not rely on an assumption that all allocations disappear.

If the input array has `n` elements and `k` pass the filter, two intermediate arrays have sizes proportional to `k`. They can be reclaimed once unreferenced, yet during execution they still add memory and GC pressure.

### Distinguishing Concepts

| Concept | Question | Common Misconception |
| --- | --- | --- |
| **Pass count** | How many elements are walked, how many times? | Multiple passes do not automatically change Big-O |
| **Allocation count** | How many new arrays/objects/structures are created? | Object count does not directly tell byte count |
| **Peak memory** | At peak, how much data is live simultaneously? | Peak memory differs from total bytes allocated over a run |
| **Garbage collection** | How much cleanup pressure do short-lived objects create? | GC pause/time depends on runtime and workload |
| **Time complexity** | How does cost grow with `n`? | Same `O(n)` can have vastly different constant factors |
| **I/O cost** | How many DB/API/file reads occur? | One `for` loop doing 1,000 queries can be worse than several RAM scans |
| **Latency/throughput** | How long per request, and how many requests handled? | Microbenchmarks do not always reflect production |

A `map` creating an output array **that must be returned** can be completely reasonable. Trying to avoid that array via shared mutation can break APIs and create harder-to-control bugs.

## 3. Running Example: Summarizing Course Enrollment Revenue

Suppose an online learning platform needs a summary of confirmed enrollments for a course.

Illustrative rules:

1. Include only records whose `courseId` matches the requested course.
2. Include only `status === "CONFIRMED"`.
3. Exclude records marked `isTestEnrollment === true`.
4. Return record count, total paid amount, and **list of IDs in exact appearance order** from the input array.
5. If there are no valid records, return count and total as 0, and an empty ID list.
6. Money here is **validated integer VND**, and totals do not exceed safe integer bounds within supported input ranges.

This is an **example** contract, not real accounting revenue recognition guidance. In real systems, recognized amounts may depend on refunds, settlement times, currencies, policy versions, and accounting ledgers.

### 3.1. Data Types

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type Enrollment = Readonly<{
  id: string;
  courseId: string;
  status: EnrollmentStatus;
  isTestEnrollment: boolean;
  paidAmountVnd: number;
}>;

type RevenueSummary = Readonly<{
  count: number;
  totalVnd: number;
  enrollmentIds: readonly string[];
}>;

function isRelevantEnrollment(
  item: Enrollment,
  courseId: string
): boolean {
  return item.courseId === courseId
    && item.status === "CONFIRMED"
    && !item.isTestEnrollment;
}
```

`isRelevantEnrollment` is named after one rule and performs no I/O; we can share it across both versions to avoid introducing logic discrepancies into the comparison. Input is assumed to be a **dense** array with no holes (not a sparse array). If the domain permits sparse arrays, verify traversal behavior before switching.

### 3.2. Pipeline Implementation

```ts
function summarizeRevenuePipeline(
  items: readonly Enrollment[],
  courseId: string
): RevenueSummary {
  const relevant = items.filter(
    item => isRelevantEnrollment(item, courseId)
  );

  const paidAmounts = relevant.map(
    item => item.paidAmountVnd
  );

  const totalVnd = paidAmounts.reduce(
    (sum, amount) => sum + amount,
    0
  );

  const enrollmentIds = relevant.map(item => item.id);

  return {
    count: relevant.length,
    totalVnd,
    enrollmentIds
  };
}
```

This is fairly clear: **filter → extract amounts → sum → extract IDs**. In return, it allocates:

- `relevant` holding selected records.
- `paidAmounts` holding the corresponding amounts.
- `enrollmentIds`, which is **the required return output**, not wasted allocation if the contract asks for the list.

Intermediate arrays `relevant` and `paidAmounts` can be eliminated. However, **output `enrollmentIds` must still exist** if the API returns a list of IDs.

### 3.3. Single Pass with Local Accumulators

```ts
function summarizeRevenueOnePass(
  items: readonly Enrollment[],
  courseId: string
): RevenueSummary {
  let count = 0;
  let totalVnd = 0;
  const enrollmentIds: string[] = [];

  for (const item of items) {
    if (!isRelevantEnrollment(item, courseId)) {
      continue;
    }

    count += 1;
    totalVnd += item.paidAmountVnd;
    enrollmentIds.push(item.id);
  }

  return { count, totalVnd, enrollmentIds };
}
```

Under the assumptions in Section 3, both functions produce **the same results and the same ID order**. The single-pass version removes two intermediate arrays. Semantically, each record is examined once, and each valid record updates both the total and the list.

**What not to claim:** a single-pass version is always faster across every JavaScript engine, every array size, and every workload. Measure with representative datasets, because compilers, JIT, internal optimizations, GC, and memory layout all affect results.

## 4. Comparing Costs Without Guessing Byte Counts

Let:

- `n` be the number of input records.
- `k` be the number of records passing the filter (`0 <= k <= n`).
- `s` be the memory size per reference/element in a specific runtime, without assuming a fixed byte count.

### 4.1. Complexity Estimates

| Option | API-Level Passes | Asymptotic Time | New Data Beyond Input |
| --- | --- | --- | --- |
| Pipeline | `filter` on `n`; two `map`s and one `reduce` on `k` | `O(n + k) = O(n)` | `relevant` ~ `k`, `paidAmounts` ~ `k`, output IDs ~ `k` |
| One pass | One `for...of` over `n` | `O(n)` | Output IDs ~ `k` |
| Totals only, no IDs returned | `reduce` or a single `for` | `O(n)` | `O(1)` accumulator state if no collection allocated |
| Generator + immediate consumption | Pulls source on demand | Usually `O(n)` | Can avoid intermediate arrays, depending on consumer |

**Both pipeline and one pass are `O(n)` time.** The main difference is how many times filtered items are scanned and intermediate structures allocated. If the API **must return `k` IDs**, both still need at least the memory proportional to that output.

### 4.2. Data Flow Diagrams

```mermaid
flowchart TD
    A["Input: n Enrollments"] --> F["filter → relevant array (k)"]
    F --> M["map paidAmount → k-number array"]
    M --> R["reduce → totalVnd"]
    F --> I["map ID → output array (k)"]
    R --> O["RevenueSummary"]
    I --> O
```

```mermaid
flowchart TD
    A["Input: n Enrollments"] --> LOOP["for...of: inspect each item"]
    LOOP --> C["count + totalVnd"]
    LOOP --> IDS["push valid ID → output"]
    C --> O["RevenueSummary"]
    IDS --> O
```

The two diagrams show **which arrays only serve intermediate calculation** and **which array is part of the return contract**. This is preliminary analysis; actual memory also includes array, callback, runtime, and source-data overhead.

## 5. Conditional Optimization: When Is Fusing Passes Worthwhile?

Consider a single pass when:

- The dataset is large, processed frequently, or the pipeline allocates multiple large intermediate arrays.
- Profiling shows allocations, GC, or collection traversal time is genuinely a hot spot.
- Aggregations **share the same filter condition** and can be computed together without obscuring logic.
- Output contracts are clear, and computations have no critical side effects or are properly guarded.
- Fusing helps **reduce duplication**, not just line count.

Keep a pipeline when:

- Data is small or infrequent, making overhead negligible.
- Steps represent **named, independent business transformations** easy to test, debug, or reuse.
- Intermediate data **is needed elsewhere**, not truly redundant.
- Fusing introduces too many accumulators, control flags, and hard-to-trace branches.
- Changing traversal risks breaking contracts without performance evidence.

A pipeline:

```ts
const visibleCourses = courses
  .filter(isPublished)
  .map(toCatalogCard);
```

can be completely appropriate when displaying a few dozen courses. Replacing it with a long mutating loop **does not automatically improve maintainability**.

## 6. “One Loop” Does Not Guarantee Better Time

Consider a snippet that looks like a single pass:

```ts
for (const enrollment of enrollments) {
  const course = await repository.loadCourse(
    enrollment.courseId
  );
  // ... compute using course ...
}
```

This is **one `for` loop**, yet it can issue **n I/O queries**, commonly known as an N+1 query pattern when preceded by an initial query. If each operation incurs network or DB latency, avoiding one intermediate array will not offset that cost.

The right questions here:

- Can data be loaded **in batches** or joined at the source?
- Are we querying the same `courseId` repeatedly?
- Do we need a concurrency cap to avoid overloading the DB?
- Can we use a projection returning only the fields actually needed?
- Must result order be preserved under parallel loading?
- Are there consistency/transaction requirements where batching changes behavior?

**Algorithmic/I/O optimization usually matters far more than changing loop syntax.** Never treat “using `for...of`” as a comprehensive optimization strategy.

## 7. Nested Loops: Cost Growing by Product of Two Sets

Another confusing loop often comes from scanning all enrollments for every course.

### 7.1. Pattern That Appears as Small Code Grows

```ts
function confirmedRevenuePerCourseSlow(
  courseIds: readonly string[],
  enrollments: readonly Enrollment[]
): number[] {
  return courseIds.map(courseId => {
    return enrollments
      .filter(item => isRelevantEnrollment(item, courseId))
      .reduce((sum, item) => sum + item.paidAmountVnd, 0);
  });
}
```

With `m` courses and `n` enrollments, we scan `n` items roughly `m` times, giving asymptotic time around **`O(m × n)`**. Each `filter` also allocates an intermediate array for that course.

When `m` and `n` are small, this can still be readable and fast enough. As both sets grow, the cost can become a hot spot.

### 7.2. Grouping with `Map` in a Single Pass

```ts
function confirmedRevenuePerCourse(
  courseIds: readonly string[],
  enrollments: readonly Enrollment[]
): number[] {
  const totalsByCourse = new Map<string, number>();

  for (const item of enrollments) {
    if (item.status !== "CONFIRMED"
        || item.isTestEnrollment) {
      continue;
    }

    const previous = totalsByCourse.get(item.courseId) ?? 0;
    totalsByCourse.set(
      item.courseId,
      previous + item.paidAmountVnd
    );
  }

  // Preserves courseIds order and duplicate IDs in the output.
  return courseIds.map(
    courseId => totalsByCourse.get(courseId) ?? 0
  );
}
```

Given `Map` key lookups with near-constant average cost across typical workloads, this is typically analyzed as **`O(n + m)` average** time, using extra memory proportional to the number `u` of distinct course IDs seen in valid records.

### 7.3. Trade-Offs to State Explicitly

| Option | Asymptotic Time | Extra Memory | What Must Be Preserved |
| --- | --- | --- | --- |
| Scan `n` records per `m` courses | `O(mn)` | Temporary filtered arrays | Output order matching `courseIds` |
| Single `Map` aggregation | Average `O(n + m)` | `O(u)` for Map + `O(m)` output | Output order and element count matching `courseIds` |

The `Map` approach **trades memory to reduce scan passes**. If `m = 1` or very few courses are aggregated, scanning directly can be simpler and avoids allocating a `Map`. For massive datasets, pushing `GROUP BY` down to the DB or streaming aggregation may fit better.

**Important:** `courseIds` may contain repeated IDs. The version above still returns one element for **each** input element, including duplicate IDs, matching the original `map`. If you switched to iterating over `Map` keys directly, you would **change the output count and order**.

## 8. Do Not Accidentally Alter Order, Count, or Uniqueness

When changing traversal strategies, small shifts can break contracts even while “total amount” tests still pass.

### Ordering

```ts
const ids = enrollments
  .filter(item => item.status === "CONFIRMED")
  .map(item => item.id);
```

Following dense-array iteration order, `filter` and `map` preserve **relative order** of selected elements.

Converting to a `Map` and emitting keys orders by **first key appearance**, differing from the full record sequence. Sorting by `paidAmountVnd` gives yet another order. Always determine which order is **part of the observable contract**.

### Duplicate Elements

```ts
const ids = ["E-1", "E-1", "E-2"];
const uniqueIds = [...new Set(ids)];
```

`uniqueIds` has two elements instead of three. If counting **number of enrollments**, blindly using `Set` corrupts business logic. Deduplicate only if the contract asks for a **set of unique identifiers**, and specify how duplicate records are handled.

### Mutation

```ts
function sortInPlace(enrollments: Enrollment[]): Enrollment[] {
  return enrollments.sort(
    (a, b) => a.paidAmountVnd - b.paidAmountVnd
  );
}
```

`sort` **mutates the original array**. If other components hold references to `enrollments`, they see the new order.

When mutation must be avoided:

```ts
function sortWithoutMutating(
  enrollments: readonly Enrollment[]
): Enrollment[] {
  return [...enrollments].sort(
    (a, b) => a.paidAmountVnd - b.paidAmountVnd
  );
}
```

This copy **allocates one extra array**, yet protects the contract against input mutation. If performance matters, measure both allocation cost and side-effect risk; never sacrifice immutability just to avoid one array.

### Object Identity

If the old version returns the original `Enrollment` references while the new version returns recreated objects via `map`, values may deep-equal while **differing by reference**. If callers rely on identity, memoization, caches, or state managers, refactoring can change behavior.

**Tests must reflect the contract:** deep equality suffices for immutable DTOs, yet is insufficient when identity/mutation is part of the real contract.

## 9. JavaScript/TypeScript Details That Easily Break Traversal Changes

### 9.1. Sparse Arrays

An array can contain **holes**:

```ts
const values = new Array<number>(3);
values[1] = 10;
```

Array methods like `filter` and `map` **do not invoke callbacks on empty slots**. Meanwhile, `for...of` iterating an Array yields `undefined` at those holes. If new code assumes every element is an object, it can crash:

```ts
for (const item of values) {
  // item may be undefined at empty slots.
}
```

For domain data, ensure inputs are **validated dense arrays**. Otherwise, preserve hole-skipping semantics, use an indexed loop checking property presence, or handle `undefined` explicitly. TypeScript's `number[]` annotation does not guarantee runtime arrays lack holes.

### 9.2. `reduce` Without an Initial Value

```ts
const sum = amounts.reduce((a, b) => a + b);
```

If `amounts` is empty, this call **throws**. When aggregating, provide a meaningful initial value:

```ts
const sum = amounts.reduce((a, b) => a + b, 0);
```

Changing an old function that threw when empty into one returning 0 is a **behavioral change** if the real contract relied on the error. Check against business requirements, not merely to turn tests green.

### 9.3. `forEach` Does Not Support `break` Like `for`

If you need to stop at the first element matching a condition, `find`, `some`, or `for...of` with `break` are clear candidates. Using `forEach` with `return` inside the callback **does not stop the rest of the traversal**.

### 9.4. Callbacks with Side Effects

```ts
const results = items.map(item => {
  auditLogger.record(item.id);
  return transform(item);
});
```

Switching to a lazy iterator can alter the order or **timing of audit logging**: callbacks run when the iterator is consumed, not when created. If the caller does not consume all items, the number of side effects changes too.

### 9.5. Getters and Proxies

Reading `item.paidAmountVnd` is not always a pure field read if the property is backed by a getter or Proxy. Coalescing two reads into one or reordering accesses can change effects or values. For plain domain records, verify fields hold snapshotted data; otherwise, write characterization tests.

## 10. Early Stopping Can Matter More Than Eliminating One Array

A pipeline like:

```ts
const matches = enrollments.filter(isLateEnrollment);
const hasLateEnrollment = matches.length > 0;
```

walks **the entire** array and allocates a list of matching items, even though it only needs to know **whether at least one item exists**. You can use:

```ts
const hasLateEnrollment = enrollments.some(isLateEnrollment);
```

`some` **stops early** upon encountering the first matching element and allocates no result array.

Similarly:

| Need | Often Worth Considering | Notes |
| --- | --- | --- |
| Does at least one valid element exist? | `some(predicate)` | Stops immediately on `true` |
| Are all elements valid? | `every(predicate)` | Stops immediately on `false` |
| Get the first valid element? | `find(predicate)` | Returns item or `undefined`; verify contract |
| Get the first index? | `findIndex(predicate)` | Returns `-1` if not found |
| Get **all** valid elements | `filter(predicate)` | Requires output collection |
| Sum / count | `reduce` or `for...of` | Watch initial value and readability |

**Do not force early-exit optimization if every element must be processed for auditing or mandatory side effects.** When logic has side effects, early exit changes how many times they execute.

## 11. Lazy Iteration and Generators: No Intermediate Arrays, With Trade-Offs

If data can be provided as `Iterable<Enrollment>`, it can be filtered lazily:

```ts
function* relevantEnrollments(
  source: Iterable<Enrollment>,
  courseId: string
): IterableIterator<Enrollment> {
  for (const item of source) {
    if (isRelevantEnrollment(item, courseId)) {
      yield item;
    }
  }
}

function summarizeFromIterable(
  source: Iterable<Enrollment>,
  courseId: string
): RevenueSummary {
  let count = 0;
  let totalVnd = 0;
  const enrollmentIds: string[] = [];

  for (const item of relevantEnrollments(source, courseId)) {
    count++;
    totalVnd += item.paidAmountVnd;
    enrollmentIds.push(item.id);
  }

  return { count, totalVnd, enrollmentIds };
}
```

The generator **does not pre-allocate a filtered array**. It yields each valid item to the consumer on demand. This helps when data arrives paginated or the source is already iterable.

### Things to Weigh

- **Lazy execution:** generator code runs as the iterator is consumed, not when the generator function is called.
- **Single-use vs. reusable:** some sources are **one-shot iterators**; re-iterating cannot be assumed to produce the same results.
- **Error timing:** errors reading the source or transforming can surface **later**.
- **Side effects:** if the consumer stops early, later items are never processed.
- **Per-element overhead:** generators/iterators carry orchestration overhead; do not assume they always beat a simple array loop.
- **Mutating data sources:** lazy iteration can observe newer data if the source is mutable; an old array snapshot differs.

If the source is already an in-memory array and output must list all IDs, a generator may **offer no practical benefit** over direct `for...of`. Do not add an abstraction layer just to “streamify” every collection.

## 12. Streaming and Async Iteration: Watch Peak Memory and Backpressure

When processing large volumes from files, database cursors, or message streams, the question is often no longer an array `filter`, but **whether the whole dataset is loaded into RAM**.

### Async Iterable Illustration

```ts
async function summarizeStream(
  source: AsyncIterable<Enrollment>,
  courseId: string
): Promise<RevenueSummary> {
  let count = 0;
  let totalVnd = 0;
  const enrollmentIds: string[] = [];

  for await (const item of source) {
    if (!isRelevantEnrollment(item, courseId)) {
      continue;
    }

    count++;
    totalVnd += item.paidAmountVnd;
    enrollmentIds.push(item.id);
  }

  return { count, totalVnd, enrollmentIds };
}
```

This avoids forcing the source to provide a full array upfront. However, because it still returns `enrollmentIds`, output memory **grows with the number of matching records**. Streaming only avoids **materializing inputs and intermediate collections**; it does not automatically make every aggregation `O(1)` memory.

If the API needs only counts and totals:

```ts
async function summarizeNumbersOnly(
  source: AsyncIterable<Enrollment>,
  courseId: string
): Promise<{ count: number; totalVnd: number }> {
  let count = 0;
  let totalVnd = 0;

  for await (const item of source) {
    if (!isRelevantEnrollment(item, courseId)) continue;
    count++;
    totalVnd += item.paidAmountVnd;
  }

  return { count, totalVnd };
}
```

Aggregate state memory in this example is **`O(1)`** aside from data held by the source, provided the source truly streams elements rather than buffering everything internally.

### Backpressure and Production Conditions

`for await...of` supports a sequential consumption pace, yet **does not automatically ensure every source implements backpressure properly**. A producer can keep buffering data in memory if uncoordinated with the consumer. Check:

- Data source behavior: cursor, stream, iterator, or an array disguised as a stream?
- Are there batch/buffer caps, timeouts, and error-time resource closing?
- Must ordering be preserved, or is parallel processing allowed?
- If the consumer slows down, does the producer pause or throttle?
- When a request is canceled, are iterators/connections cleaned up?
- Could retries, transactions, or checkpoints cause a record to be processed multiple times?

**Streaming is an architectural change affecting errors, ordering, and lifecycles**, not merely replacing `map` with `for await`.

## 13. Changing Transformation Order Can Change Results

A common refactoring mistake is assuming `filter`, `map`, and `reduce` can be reordered freely.

### 13.1. `filter` Before vs. After `map` Are Not Always Equivalent

```ts
const eligibleIds = enrollments
  .filter(item => item.status === "CONFIRMED")
  .map(item => item.id);
```

If changed to:

```ts
const ids = enrollments.map(item => item.id);
// status is no longer available to filter the original way.
```

you **lost the data needed for filtering**. Filtering after mapping requires retaining sufficient fields, potentially allocating larger intermediate objects.

### 13.2. `reduce` and Addition Order

For floating-point numbers, addition is not always strictly associative:

\[
(a+b)+c \ne a+(b+c)
\]

in every IEEE-754 case. Changing iteration order or using parallel reduction can yield slightly different totals for certain floats.

Using **integer VND** reduces some risks, yet you must still guard `Number.isSafeInteger` and ensure sums stay within JavaScript's exact integer range. For real monetary systems, confirm representation, rounding, and whether `bigint`/decimals are needed; **never change numeric types during a loop refactor**.

### 13.3. Side Effects and Processing Order

If the original loop is:

```ts
for (const item of enrollments) {
  await audit.write(item.id);
  await notify.send(item.id);
}
```

observable order is **audit then notify per item**. Changing to:

```ts
await Promise.all(
  enrollments.map(async item => {
    await audit.write(item.id);
    await notify.send(item.id);
  })
);
```

can execute multiple items **concurrently**, altering inter-item order and causing load spikes; partial errors, retries, and cancellation also differ. That is not a pure traversal refactor.

A `Promise.all` pipeline can also allocate a large array of Promises and scale concurrency linearly with element count. If concurrency is needed, define **bounds, idempotency, ordering, rate limits, and contracts** before switching.

## 14. Do Not Mutate a Collection While Iterating Without Understanding the Contract

An error-prone example:

```ts
for (let i = 0; i < enrollments.length; i++) {
  if (enrollments[i].status === "CANCELLED") {
    enrollments.splice(i, 1);
  }
}
```

After `splice(i, 1)`, trailing elements shift left. Yet the loop increments `i`, so **the element that shifted into index `i` can be skipped**.

You can use `filter` to create a new array:

```ts
const active = enrollments.filter(
  item => item.status !== "CANCELLED"
);
```

This **allocates a new array** while leaving input unmodified. That can be a better choice because it is readable and preserves source immutability.

If **in-place mutation is mandatory** due to contract or memory bounds, use an algorithm valid for the required order, such as backward iteration or compact-in-place. However:

- Backward iteration can alter side-effect order.
- Compact-in-place mutates input, potentially affecting other callers.
- Never switch from immutable input to mutation just to avoid one array.
- Tests must include **two consecutive items to remove** to catch skipped-element bugs.

**Allocation cost cannot be evaluated separately from mutation and ownership contracts.**

## 15. From `O(n²)` to `O(n)`: Choose the Right Data Structure

A frequent task: finding students whose IDs appear in an approved list.

```ts
const approved = enrollments.filter(item =>
  approvedStudentIds.includes(item.id)
);
```

If `approvedStudentIds` is an array of `m` elements and `enrollments` has `n` elements, array `includes` can take `O(m)` per check, giving worst-case **`O(nm)`** time.

If the approved list is queried repeatedly, build a `Set`:

```ts
const approvedIdSet = new Set(approvedStudentIds);

const approved = enrollments.filter(item =>
  approvedIdSet.has(item.id)
);
```

With efficient average-case lookup in `Set`, overall time is typically modeled as **`O(n + m)` average**, at the cost of **`O(m)` extra memory** for the Set.

### Should You Always Use a Set?

No. If `m` is tiny, an array may be fast enough and simpler. If looking up only once, building a `Set` can cost more than a single scan. If you need occurrence counts, `Set` also **discards multiplicity** from the source list.

**Efficient traversal often begins by picking the data structure matching the operation**, not shortening the loop.

## 16. Measuring Performance: Benchmark the Right Question

You cannot conclude solely from “on my machine version A ran faster.” A trustworthy measurement needs:

- **Representative inputs:** small/medium/large sizes and varying filter pass rates.
- **Identical results:** verify both implementations produce equivalent outputs before comparing.
- **Identical environment:** same Node/runtime, build flags, and suitable hardware.
- **Warm-up:** JIT can make early runs behave differently from later runs.
- **Repeated trials:** avoid concluding from a single run.
- **Separate time and memory:** a faster version may consume more heap, or vice versa.
- **Monitor GC when relevant:** timing and allocations are affected by GC, background load, and caches.
- **Do not mix uncontrolled I/O:** for in-RAM computation, use prepared data; for real systems, measure DB/HTTP cost separately.

### 16.1. Illustrative TypeScript Benchmark Harness on Node.js

```ts
import { performance } from "node:perf_hooks";

type BenchResult = Readonly<{
  name: string;
  timesMs: readonly number[];
}>;

function benchmark(
  name: string,
  run: () => RevenueSummary,
  warmups = 20,
  iterations = 100
): BenchResult {
  for (let i = 0; i < warmups; i++) {
    run();
  }

  const timesMs: number[] = [];

  for (let i = 0; i < iterations; i++) {
    const start = performance.now();
    const result = run();
    const end = performance.now();

    // Consume result and check a basic invariant.
    if (result.count !== result.enrollmentIds.length) {
      throw new Error("INVALID_BENCH_RESULT");
    }

    timesMs.push(end - start);
  }

  return { name, timesMs };
}
```

Example usage (assuming `sampleEnrollments` was constructed once from test data):

```ts
const pipelineResult = benchmark(
  "pipeline",
  () => summarizeRevenuePipeline(sampleEnrollments, "C-1")
);

const onePassResult = benchmark(
  "one-pass",
  () => summarizeRevenueOnePass(sampleEnrollments, "C-1")
);
```

**This is an illustrative harness, not a rigorous benchmark sufficient for production decisions.** For very short workloads, `performance.now()` overhead and timer resolution can add noise. Measurements also vary across runs due to GC, JIT compilation, CPU frequency scaling, and heap state. In real evaluations, use dedicated benchmark/profiler tools or design sufficiently long runs, validate outputs, and run under near-production configurations.

### 16.2. Do Not Look Only at Averages

Examine the **median**, latency distribution, variance across runs, total allocations/GC if available, and performance across different sizes and selectivity ratios. For critical APIs, **tail latency** often matters more than mean time.

Never claim a figure like “30% faster” without real measurements, environment details, and dataset descriptions.

### 16.3. Measuring Memory Properly

In Node.js, `process.memoryUsage()` exposes metrics such as `heapUsed`, yet the delta before and after a single call **does not equal total bytes allocated**. GC may run between the two readings; memory can also remain on the heap even after temporary objects become unreachable. To compare concrete allocations, use heap/CPU profilers and runtime allocation trackers.

A change creating fewer objects **has the potential** to reduce GC pressure, yet representative workload measurements are required to confirm actual gains.

## 17. Stop Conditions, Errors, and Contracts to Preserve

When changing traversal strategies, specify clearly:

| Aspect | Question to Answer | Test Example |
| --- | --- | --- |
| **Element set** | Were the exact right records chosen? | Other course, `PENDING`, `CANCELLED`, test enrollments |
| **Ordering** | Input order or sorted order in output? | IDs A, B, A preserved if required |
| **Duplicates** | Are duplicate-ID records kept? | Two records with same ID both counted if contracted |
| **Empty case** | What is returned with zero matches? | Count 0, total 0, IDs `[]` |
| **Currency units** | Integers, rounding, total bounds? | Large values near safe integer limit |
| **Side effects** | When and how many times are audit/log/send called? | Verify call count and order |
| **Errors** | At which step are errors thrown, and what stays updated? | Bad input or mid-stream source failure |
| **Mutation** | Is mutating input allowed? | Before/after input deep-equal or reference checks |
| **Early exit** | Must it walk everything or stop when done? | Predicate match at start, middle, and end |
| **Asynchrony** | How are Promises/cursors ordered? | Failures and out-of-order completions |
| **Array holes** | Are sparse arrays within contract? | If so, test empty-slot handling |
| **Single-use sources** | Can the iterator be re-iterated? | One-shot generator consumed exactly once |

**An optimization is valid only when it preserves observable and contracted properties.** Not every project needs to test every property, yet you must be explicit about what belongs to the contract.

## 18. Tests Comparing Two Traversal Approaches

### 18.1. Characterization Test Before Editing

For the two summary functions in Section 3, construct a fixture with excluded records and duplicate IDs:

```ts
const sample: readonly Enrollment[] = [
  {
    id: "E-1",
    courseId: "C-1",
    status: "CONFIRMED",
    isTestEnrollment: false,
    paidAmountVnd: 100_000
  },
  {
    id: "E-2",
    courseId: "C-1",
    status: "PENDING",
    isTestEnrollment: false,
    paidAmountVnd: 80_000
  },
  {
    id: "E-3",
    courseId: "C-2",
    status: "CONFIRMED",
    isTestEnrollment: false,
    paidAmountVnd: 50_000
  },
  {
    id: "E-1",
    courseId: "C-1",
    status: "CONFIRMED",
    isTestEnrollment: false,
    paidAmountVnd: 20_000
  },
  {
    id: "E-4",
    courseId: "C-1",
    status: "CONFIRMED",
    isTestEnrollment: true,
    paidAmountVnd: 1_000_000
  }
];
```

Under the example contract, both `E-1` records are counted **separately** because we are aggregating records and **not deduplicating**. A real system must confirm whether repeated IDs are valid data or an error to reject.

```ts
const expected: RevenueSummary = {
  count: 2,
  totalVnd: 120_000,
  enrollmentIds: ["E-1", "E-1"]
};

expect(summarizeRevenuePipeline(sample, "C-1"))
  .toEqual(expected);

expect(summarizeRevenueOnePass(sample, "C-1"))
  .toEqual(expected);
```

### 18.2. Testing Empty Input and No Matching Records

```ts
expect(summarizeRevenuePipeline([], "C-1"))
  .toEqual({
    count: 0,
    totalVnd: 0,
    enrollmentIds: []
  });

expect(summarizeRevenueOnePass(sample, "NOT-FOUND"))
  .toEqual({
    count: 0,
    totalVnd: 0,
    enrollmentIds: []
  });
```

### 18.3. Differential Testing Across Many Valid Inputs

When two implementations must share the same contract, generate many valid record arrays and compare:

```ts
// Pseudocode: testCases generated within the confirmed input domain.
for (const testCase of testCases) {
  const original = summarizeRevenuePipeline(
    testCase.items,
    testCase.courseId
  );
  const optimized = summarizeRevenueOnePass(
    testCase.items,
    testCase.courseId
  );

  expect(optimized).toEqual(original);
}
```

**Never rely on differential testing alone as the business oracle.** If the old version has a bug (e.g., accidentally counting test enrollments), a new version with the same bug still matches it. Always include independent contract-based expected tests.

### 18.4. Non-Mutation Test

```ts
const input = sample.map(item => ({ ...item }));
const before = input.map(item => ({ ...item }));

summarizeRevenueOnePass(input, "C-1");

expect(input).toEqual(before);
```

This tests simple value data. If the contract must protect **object references** or has nested mutable fields, add stronger checks. The summary function here must not mutate input.

## 19. Relationship to Other Code Smells

| Code Smell | Connection to Confusing Loops | How to Verify |
| --- | --- | --- |
| **Long Method** | Large loop mixing filtering, totals, I/O, mutation, and many branches | Extract named functions by responsibility, keeping side-effect order |
| **Duplicate Code** | Multiple places repeat the same filter or aggregation | Same contract, or only similar syntax? |
| **Large Class** | Service holds many kinds of loops and unrelated accumulator state | Does each flow have its own owner and lifecycle? |
| **Feature Envy** | Loop reads deeply into another object's state to make decisions | Which policy owns the rule; move method or use projection? |
| **Shotgun Surgery** | Adding an enrollment status forces editing filters across many loops | Can a shared named predicate and tests be extracted? |
| **Data Clumps** | Multiple accumulators travel together across helpers | Would a calculation-scoped parameter object be clearer? |
| **Temporary Field** | Loop accumulators promoted to shared instance fields | Can they remain local to each call? |
| **Global Data** | Aggregator uses a global mutable Map or accumulator | Is state properly scoped per request/tenant? |
| **Premature Generalization** | Building a stream/iterator framework for a tiny array | Do real needs and measured gains justify it? |
| **Repeated Conditionals** | Same type/status filter repeated across loops | Shared business rule needing centralization? |

A readable `for` loop with clearly named variables and a single purpose **is not a smell just for being a loop**. Conversely, a long `filter/map/reduce` chain can still be confusing if callbacks contain heavy conditionals and side effects.

## 20. Decision Workflow Before Changing Traversal

```mermaid
flowchart TD
    A["Observe confusing loop or pipeline"] --> B["Write contract: outputs, order, mutation, errors, side effects"]
    B --> C["Estimate n, k, passes, allocations, and I/O"]
    C --> D{"Evidence of bottleneck or poor maintainability?"}
    D -- "Not yet" --> E["Keep clear form, add tests if needed"]
    D -- "Yes" --> F["Propose small change: fuse, Map, Set, early exit, stream"]
    F --> G["Compare semantics via edge and differential tests"]
    G --> H["Measure CPU, memory, GC on representative data"]
    H --> I{"Significant gain and acceptable risk?"}
    I -- "Yes" --> J["Keep new approach, document trade-offs"]
    I -- "No" --> K["Revert to more readable approach"]
```

A practical workflow:

1. **State the concrete problem:** pipeline allocates huge arrays; or nested loops re-scan data? Avoid vague claims like “this code is unoptimized.”
2. **Lock the observable contract:** element set, ordering, multiplicity, mutation, errors, side effects, and historical data if any.
3. **Determine scale and frequency:** dozens of elements or millions? Once a day or on every request?
4. **Preliminary cost analysis:** `O(n)`, `O(nm)`, intermediate arrays, `Map`/`Set`, I/O, and required outputs.
5. **Name the intent:** `isRelevantEnrollment` and `summarizeRevenue` often matter more than syntax swaps.
6. **Choose a narrow change:** single pass, `some`, `find`, `Map`, `Set`, generator, or batch query when truly appropriate.
7. **Preserve side-effect boundaries:** do not simultaneously turn sequential execution into `Promise.all` or break transactions.
8. **Lock behavior:** test edge cases, duplicates, order, empty inputs, mutation, and errors.
9. **Measure on representative workloads:** time, heap/GC, and API impact; do not conclude from an isolated microbenchmark.
10. **Record results and limits:** which approach was kept, why, which dataset was tested, and remaining unverified risks.

### Pull Request Note Template

```text
Observed problem:
  filter -> map -> reduce allocates intermediate arrays on large datasets.

Contract:
  CONFIRMED only + exclude test enrollments.
  Preserve ID order and keep duplicate records per input.
  No mutation or I/O during aggregation.

Scale/measurements:
  [n, k/n ratio, call frequency, environment, profiling]

Old approach:
  [passes, main allocations, complexity]

New approach:
  [one pass / Map / Set / lazy / streaming / unchanged]

Tests:
  [empty, wrong course, status, duplicate, order, safe integer]

Trade-offs:
  [readability, heap, GC, output boundaries, source data]

Conclusion:
  [measured gains, limits, and unknowns]
```

## 21. Practice Exercise: Learner Activity Report

A job builds a list of learners to remind about completing a lesson. Illustrative data:

```ts
type LearningActivity = Readonly<{
  learnerId: string;
  courseId: string;
  completed: boolean;
  isArchived: boolean;
  minutesSpent: number;
}>;

function buildReminderReport(
  activities: readonly LearningActivity[],
  courseId: string
) {
  const active = activities.filter(
    item => item.courseId === courseId && !item.isArchived
  );
  const unfinished = active.filter(item => !item.completed);
  const minutes = unfinished.map(item => item.minutesSpent);
  const totalMinutes = minutes.reduce((sum, value) => sum + value, 0);
  const learnerIds = unfinished.map(item => item.learnerId);

  return { learnerIds, totalMinutes };
}
```

Assumed contract: **keep every unfinished activity record**, even if `learnerId` repeats; list follows source order; `totalMinutes` sums those exact records; do not mutate input. No notifications or I/O happen inside this function.

### Tasks

1. **Map allocations:** how many intermediate arrays are created? Which array is required output?
2. **Estimate complexity:** given `n` activities, `a` active, and `u` unfinished, state pass count and asymptotic time.
3. **Write a single-pass version** using `for...of`, keeping only necessary accumulators.
4. **Protect order and count:** if two records share `learnerId`, may the new version use a `Set`?
5. **State when to keep the pipeline:** e.g., small data where each step is crystal clear.
6. **Design a benchmark:** how would you test small/large `n` and low/high `u/n` ratios?
7. **Add tests:** empty, different course, archived, completed, duplicate IDs, 0 minutes, non-mutated input.
8. **Explain why** if the job sends notifications via `Promise.all`, that is a different issue from merely reducing array allocations.
9. **If only a boolean flag “has any unfinished learner” is needed**, would you choose `filter` or `some`? Why?
10. **If `activities` comes from a DB with millions of rows**, should you call `findAll()` and `filter` in memory, or consider querying/streaming? State sorting and consistency risks.

### Reference Hints

- `active`, `unfinished`, and `minutes` are **three intermediate arrays**; `learnerIds` is the output. Total time remains **`O(n)`** in passes, yet allocations scale with records passing each step.
- Under the given contract, one loop can check `courseId`, `isArchived`, and `completed`, then add `minutesSpent` and `push(learnerId)`. No temporary arrays are needed.
- Do not use `Set` to deduplicate learners if output must retain **every record**.
- `some` fits better when only a boolean is needed and early stopping is allowed; `filter` allocates an array of all matches.
- With DBs or streams, specify **stable ordering**, snapshot/transaction, batch size, memory limits, error handling, and cursor closing.
- If `minutesSpent` could be non-integer or overflow sums, validate the contract. That is a separate data concern; do not silently alter logic while refactoring traversal.
- Do not claim one pass “speeds up by X%” without benchmarking on the right data and runtime.

## 22. Key Takeaways

**Allocation cost and traversal strategy are two sides of a single design decision.** A `filter/map/reduce` pipeline can be readable and correct; a `for...of` loop can eliminate intermediate arrays; `Map` or `Set` can cut repeated searches; generators and streaming can avoid holding all input data in memory. Each choice carries **distinct trade-offs across readability, memory, CPU, I/O, and semantics**.

Before changing a loop, answer:

1. **Is any intermediate data truly unnecessary?**
2. **Are we re-scanning data or issuing I/O per element?**
3. **Does the new traversal preserve ordering, duplicates, mutation contracts, errors, side effects, and early stopping?**
4. **Do we have tests and representative measurements proving the change is worthwhile?**

**A good loop is not the one with the fewest lines or fewest allocations in every circumstance.** It is the loop that **expresses purpose clearly, honors its contract, and uses resources proportional to real needs**.
