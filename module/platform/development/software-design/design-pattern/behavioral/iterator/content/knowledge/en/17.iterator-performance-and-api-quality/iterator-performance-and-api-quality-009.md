# Measuring Usage Scenarios Before Optimizing Traversal

`Iterator` lets code process elements one after another without depending on how the collection stores data. However, using `Iterator` does not automatically make a loop faster. Performance depends on the data structure, how many elements are actually read, operations inside the loop, how the collection is modified, and the program's concurrency requirements.

When optimizing a traversal mechanism, start from real usage scenarios: does the program traverse the entire collection or typically stop early, read or remove elements, how large is the collection, is it modified during traversal, and do multiple threads access the data concurrently? Only then measure, locate the bottleneck, and choose an appropriate implementation. The goal is to preserve program semantics while improving costs proven to be significant.

## 1. Identify the Scenario to Measure

A measurement is meaningful only when it mirrors the work the application actually performs. Before writing a benchmark, describe the data path and pose concrete questions.

| Scenario | What to observe |
|---|---|
| Full collection traversal | Time for one traversal pass and iterator creation cost |
| Searching for an element and stopping early | Typical position of the target element and number of elements read |
| Filtering or removing elements | Condition evaluation cost, collection mutation, and data shifting |
| Repeated traversals | Total cost across multiple passes, potential reuse of data or results |
| Small vs. large collections | Fixed overhead vs. cost scaling with element count |
| Collection modified during traversal | Behavior during insertions, removals, or updates |
| Multi-threaded concurrent access | Correctness, synchronization contention, and coordination cost |

Do not measure only a collection with a handful of elements and extrapolate to large datasets. Conversely, a benchmark with millions of elements may also fail to represent the application if most real requests read only the first few elements.

Document inputs, sizes, data distribution, pass counts, stopping conditions, and expected outputs. When comparing two traversal approaches, both must perform the same work and return equivalent results. If one approach skips elements or omits filtering logic, faster numbers prove nothing.

## 2. Separate Iterator Cost from Data-Structure Cost

`Iterator` provides a traversal interface. The data structure determines how the next element is found and the cost of other operations. Two loops with nearly identical syntax can have vastly different complexities.

| Java data structure | Traversal via iterator | Notes when choosing traversal |
|---|---|---|
| `ArrayList` | Full traversal is `O(n)`; `hasNext()` and `next()` have constant cost under the standard model | Indexed access is also `O(1)` per lookup; both iterator and index loop have `O(n)` total cost |
| `LinkedList` | Full traversal is `O(n)`, stepping from current node to next node | Calling `get(i)` repeatedly in an index loop can become `O(n²)` |
| `ArrayDeque` | Full traversal is `O(n)` | Useful for queues and stacks; an iterator does not make the collection thread-safe |
| `HashSet` | Full traversal typically depends on both element count and hash table capacity; roughly `O(size + capacity)` | Excessively large table capacity relative to element count can add traversal overhead |
| `TreeSet` | In-order traversal is `O(n)` for the full pass | Insert, delete, and lookup have different costs from `HashSet`; choose by ordering and query needs |
| Concurrent collections | Depends on collection type and its iterator contract | Check whether the iterator is snapshot, weakly consistent, or otherwise; do not infer semantics from interface name alone |

For example, both snippets below traverse a list:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

for (int i = 0; i < values.size(); i++) {
    process(values.get(i));
}

for (Iterator<Integer> it = values.iterator(); it.hasNext();) {
    process(it.next());
}
```

With `ArrayList`, both approaches have linear total complexity. There is no basis to assume an index loop or `Iterator` is always faster; actual results also depend on JIT, element type, work inside `process`, and the runtime environment.

Swapping in `LinkedList`, the index loop calls `get(i)` repeatedly. Each access may have to walk partway through the list, pushing total work close to quadratic. `Iterator` retains the current position and steps directly to the next node, keeping a pass linear. This is a data-structure and algorithmic difference, not magic inherent to `Iterator` syntax.

## 3. Understand the Cost of Each Operation Inside the Loop

The duration of a traversal pass consists of more than fetching the next element. Break the work down into parts:

- **Initialization:** creating the iterator, allocating auxiliary objects if any, and preparing state.
- **Control:** checking `hasNext()`, calling `next()`, and evaluating branch conditions.
- **Element processing:** computation, method calls, accessing related data, or performing I/O.
- **Data mutation:** removing, inserting, or updating elements may trigger shifts, allocations, or synchronization.
- **Result construction:** building a new list, string, set, or intermediate objects.

If the loop body calls a database or performs I/O, that cost can dwarf iterator control overhead. Changing loop syntax without analyzing the loop body usually fails to fix the primary bottleneck.

Also distinguish asymptotic complexity from measured runtime. `O(n)` describes scaling trends as data grows; it does not tell you whether an operation has a large or small constant factor, allocates memory, causes cache misses, or suffers thread contention. When data size is small, fixed overhead can dominate. When data size is large, algorithm choice or memory layout usually becomes decisive.

## 4. Use Java `Iterator`, `Iterable`, and `ListIterator` According to Contract

For a collection implementing `Iterable`, the `for-each` loop is the concise syntax for sequential traversal. In Java code, write `Iterator` explicitly when traversal control is needed:

```java
List<String> names = new ArrayList<>(
    List.of("An", "Bình", "Chi", "Dũng")
);

for (Iterator<String> it = names.iterator(); it.hasNext();) {
    String name = it.next();

    if (name.isBlank()) {
        it.remove();
    } else {
        process(name);
    }
}
```

`hasNext()` checks whether another element remains and must not advance the traversal position. `next()` returns the next element and advances the iterator; if exhausted, it must throw `NoSuchElementException`. `remove()` is an optional operation: when supported, it removes the element most recently returned by `next()`. Do not call `remove()` before `next()` or repeatedly for the same element; the iterator may throw `IllegalStateException`. Some iterators do not support removal and throw `UnsupportedOperationException`.

The `Iterable` interface lets an object supply an iterator. For re-traversable collections, each call to `iterator()` should generally create independent traversal state. If a data source allows only a single pass—such as a consuming data stream—the API must state that limitation clearly instead of misleading callers into expecting restartability.

`ListIterator` extends list traversal to two directions and in-place editing at the current position:

```java
List<String> names = new ArrayList<>(List.of("An", "Chi"));

ListIterator<String> it = names.listIterator();
while (it.hasNext()) {
    String name = it.next();

    if (name.equals("Chi")) {
        it.set("Châu");       // Replaces the element just read
        it.add("Dũng");       // Inserts at the iterator position
    }
}
```

`ListIterator` also offers `hasPrevious()`, `previous()`, `nextIndex()`, and `previousIndex()`. Use it when business logic truly needs bidirectional traversal or list modification at the cursor. If only sequential reading is needed, `Iterator` has a simpler contract.

When implementing a custom iterator, keep the contract clear and state minimal:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRange implements Iterable<Integer> {
    private final int start;
    private final int endExclusive;

    public IntRange(int start, int endExclusive) {
        if (endExclusive < start) {
            throw new IllegalArgumentException(
                "endExclusive must be >= start"
            );
        }
        this.start = start;
        this.endExclusive = endExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = start;

            @Override
            public boolean hasNext() {
                return current < endExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current++;
            }
        };
    }
}
```

Each `IntRange` iterator keeps its own `current` variable, so two traversals do not share position. `hasNext()` only inspects state; `next()` advances the position. This iterator does not support `remove()`, fitting a numeric sequence defined by two immutable bounds. The example also demonstrates that all elements need not be pre-materialized in memory to support traversal.

## 5. Measure with Controlled Benchmarks

Do not wrap a loop in a single `System.nanoTime()` call to conclude which approach is faster. Results can be distorted by JIT compilation, warm-up, garbage collection, OS scheduling, CPU frequency scaling, and background tasks. Manual timing can help for rough observation, yet is unreliable for micro-level comparisons.

In Java, JMH (Java Microbenchmark Harness) is suitable for building microbenchmarks. The example below compares three ways of traversing an `ArrayList` and returns the sum so the result is consumed:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class IterationBenchmark {
    @Param({"1000", "100000"})
    int size;

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            values.add(i);
        }
    }

    @Benchmark
    public long iteratorLoop() {
        long sum = 0;
        Iterator<Integer> it = values.iterator();

        while (it.hasNext()) {
            sum += it.next();
        }
        return sum;
    }

    @Benchmark
    public long enhancedForLoop() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long indexLoop() {
        long sum = 0;
        for (int i = 0; i < values.size(); i++) {
            sum += values.get(i);
        }
        return sum;
    }
}
```

This is an illustrative benchmark for `ArrayList`; it does not represent every collection or every application. To run the example in a project, configure the JMH dependencies and runner plugin per your version's instructions. You can add a separate benchmark for `LinkedList`, though keep sizes reasonable when benchmarking an index loop because repeated `get(i)` can take a very long time.

A trustworthy benchmark has the following properties:

1. **Prepare data outside the measured section:** use `@Setup` to construct the collection before timing the traversal. If the application actually builds the collection per request, create a separate benchmark measuring that whole workflow.
2. **Include warm-up and multiple measurements:** the JVM needs time to compile hot code. Multiple iterations and forks reduce single-JVM-state variance.
3. **Consume the result:** return a sum, use `Blackhole`, or equivalent so the benchmark is not optimized away as dead code.
4. **Compare identical work:** same data, same filter conditions, same number of processed elements, and same result computation.
5. **Test multiple sizes and data patterns:** include typical production sizes, small cases, large cases, and meaningful data distributions.
6. **Record the environment:** JDK version, JVM flags, CPU, memory, OS, and benchmark configuration.
7. **Inspect variance as well:** examine error margins and stability across runs, not just the lowest average number.

Microbenchmarks answer narrow questions about the cost of a code snippet. After finding an improvement, validate with application-level benchmarks or profiling on realistic workflows. A loop that is a few percent faster may be negligible if it represents a tiny fraction of total processing time.

## 6. Evaluate Collection Mutation and Concurrent Traversal

An iterator is typically bound to its source collection. Mutating the collection during traversal must therefore respect the iterator's contract.

For standard collections like `ArrayList`, iterators are usually fail-fast: if the collection structure is modified outside iterator-supported operations, the iterator may throw `ConcurrentModificationException`. Example:

```java
List<String> names = new ArrayList<>(
    List.of("An", "Bình", "Chi")
);

for (String name : names) {
    if (name.startsWith("B")) {
        names.remove(name); // May cause ConcurrentModificationException
    }
}
```

If removal during traversal is needed, use `Iterator.remove()` when supported:

```java
Iterator<String> it = names.iterator();
while (it.hasNext()) {
    if (it.next().startsWith("B")) {
        it.remove();
    }
}
```

If the goal is to remove all elements matching a predicate, `removeIf(predicate)` expresses intent directly and lets the collection pick a suitable implementation:

```java
names.removeIf(name -> name.startsWith("B"));
```

Fail-fast is a best-effort bug-detection mechanism, not a thread-synchronization guarantee. Do not rely on always receiving `ConcurrentModificationException` to enforce correctness. If multiple threads access the same collection, you need an explicit synchronization policy or a concurrent collection matching the requirements.

Concurrent collections have differing iterator contracts:

- Iterators of `ConcurrentHashMap` and `ConcurrentLinkedQueue` are weakly consistent: they may reflect some concurrent changes and do not require a fixed snapshot. They do not act as an immutable capture as of start time.
- `CopyOnWriteArrayList`'s iterator traverses a snapshot of the array as of iterator creation time. It stays stable when the collection changes afterward, yet writes must copy the array and the iterator does not support `remove()`.
- For synchronized wrappers like `Collections.synchronizedList`, Java documentation requires callers to lock on the list throughout the entire traversal to avoid unprotected concurrent access. Locking only individual `hasNext()` or `next()` calls does not protect the full pass.

Choose the policy based on workload. If reads are frequent and writes are rare, snapshots can make sense despite high write cost. If continuous concurrent updates are needed, weakly consistent collections may fit if business logic accepts observing changing data during traversal. If a consistent point-in-time state is needed, define an appropriate snapshot or synchronization mechanism. Do not switch to a concurrent collection merely to dodge exceptions; first establish what outcomes the application must guarantee.

## 7. Optimize Based on Evidence

When benchmarks or profilers show traversal is a significant cost, test changes in an explainable order:

- **Pick the right data structure:** use `ArrayList` when indexed access and sequential traversal are needed; consider other structures when insertions, removals, lookups, or ordering requirements dominate.
- **Avoid complexity blow-ups:** such as traversing a `LinkedList` with repeated `get(i)` or nesting linear searches.
- **Stop once enough results are found:** if business logic only needs the first matching element, do not traverse the whole collection.
- **Reduce per-iteration work:** avoid recomputing invariants, allocating unnecessary intermediate objects, or making per-element I/O calls when batching is possible.
- **Choose explicit mutation mechanisms:** use `Iterator.remove()`, `ListIterator`, `removeIf`, or a collection matching the needed semantics.
- **Weigh memory and allocation:** copying can simplify traversal at the cost of `O(n)` memory and copy time; do so only when semantic or performance benefits are measured.
- **Keep the API understandable:** do not write a complex custom iterator just to replace a simple loop without evidence and a clear contract.

After each change, re-run the same benchmark, verify outputs, and re-measure the high-level workflow. If gains are unstable or make no meaningful difference to real runtime, prefer the cleaner, more maintainable version.

## 8. Iterator API Quality Is Also Part of Performance

A good iterator API helps callers do the right thing with minimal assumptions. API quality directly affects bugs, allocation costs, and future optimization headroom.

- **Consistent contract:** state clearly whether the iterator can be re-traversed or is single-use, element ordering, behavior upon exhaustion, and which operations are supported.
- **Minimal state:** store only position and data needed to locate the next element. Avoid materializing all results upfront when the source can yield sequentially.
- **No surprising side effects:** `hasNext()` should not consume elements or mutate the source. Reading data should occur in clearly documented operations like `next()`.
- **Transparent mutation semantics:** describe what happens when the source collection changes; do not leave callers guessing whether an iterator is snapshot or fail-fast.
- **Purpose-fit exceptions:** use `NoSuchElementException` when calling `next()` past the end; use `UnsupportedOperationException` for unsupported optional operations; avoid using exceptions for normal control flow.
- **Independently testable:** two iterators created from the same object maintain independent state if the API promises multiple traversals.

Do not expose specialized APIs or internal optimizations in the public contract before there is real demand. A small API with predictable behavior is usually easier to test and easier to refactor internally.

## 9. Test Edge Cases Before Accepting Optimizations

Benchmarks measure speed, while tests verify the program remains correct. A change that speeds up a loop while dropping elements or altering processing order is an invalid change.

For custom iterators or code using iterators, test at least these cases:

| Case | Outcome to verify |
|---|---|
| Empty collection | `hasNext()` returns `false`; no elements are processed |
| Single element | Element is returned exactly once |
| Repeated `hasNext()` calls | Does not alter traversal position |
| Calling `next()` to exhaustion | Each element appears per contract; subsequent call throws `NoSuchElementException` |
| Two iterators from one source | Each iterator maintains separate state if source supports re-traversal |
| Calling `remove()` at invalid times | Receives `IllegalStateException` or `UnsupportedOperationException` per state and contract |
| Removal via iterator | Element is removed once without skipping the following element |
| External collection modification | Behavior matches the iterator type's contract; do not rely on fail-fast as synchronization |
| Bidirectional traversal | `ListIterator` returns accurate elements and indices in both directions |
| Concurrent traversal | Output aligns with the chosen snapshot, weakly consistent, or locking contract |

A simple test suite can be written for `IntRange`'s iterator:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntRangeTest {
    @Test
    void iteratesFromStartToEndExclusive() {
        List<Integer> actual = new ArrayList<>();

        for (int value : new IntRange(2, 5)) {
            actual.add(value);
        }

        assertEquals(List.of(2, 3, 4), actual);
    }

    @Test
    void emptyRangeHasNoNextElement() {
        Iterator<Integer> it = new IntRange(4, 4).iterator();

        assertFalse(it.hasNext());
        assertThrows(NoSuchElementException.class, it::next);
    }

    @Test
    void iteratorsHaveIndependentPositions() {
        IntRange range = new IntRange(1, 3);
        Iterator<Integer> first = range.iterator();
        Iterator<Integer> second = range.iterator();

        assertEquals(1, first.next());
        assertEquals(1, second.next());
        assertEquals(2, first.next());
    }
}
```

This test suite verifies ordering, the exclusive upper bound, exhaustion behavior, and independent state. For iterators supporting removal or reading mutable data, add corresponding tests for the specific contract.

## 10. Decision Workflow

You can follow this workflow for performance issues involving `Iterator`:

1. **Describe the workload:** identify collection, size, pass count, stopping condition, and per-element work.
2. **Verify correctness:** write or run tests to pin expected output and semantics under collection mutation.
3. **Measure a baseline:** use representative data and benchmarks with warm-up and multiple runs; record the environment.
4. **Find the root cause:** examine complexity, profiler output, allocations, memory access, I/O, and synchronization contention.
5. **Test one hypothesis-driven change:** such as switching data structures, avoiding repeated index lookups, or stopping traversal early.
6. **Re-measure and re-test:** compare equivalent work, verify stable gains, and ensure the contract remains intact.
7. **Keep valuable changes:** document the rationale, measurements, and applicability limits so maintainers understand the decision.

A good conclusion does not simply state "Iterator is faster." It specifies which collection, what size, what workload, how it was measured, and the observed difference. For example: "For large linked lists, sequential traversal via `Iterator` keeps total cost linear; an index loop calling `get(i)` repeatedly causes total cost to grow sharply. For `ArrayList` in the same benchmark, all three traversal styles have linear complexity and should be measured on the target JDK and realistic workload before choosing."

Optimize traversal when measurements show it significantly affects the application. Without evidence, prioritize the right data structure, clear iterator contracts, and readable code.
