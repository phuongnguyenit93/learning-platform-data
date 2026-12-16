# Iterator and Spliterator: Partitioning Scopes for Parallel Processing

In the Iterator design pattern, a traversal object provides sequential access without coupling client code to the internal storage structure. In Java, `Iterator` handles fetching elements one by one in order well. When a data source needs to be divided into independent parts for parallel processing, the `Spliterator` API adds partitioning capabilities along with metadata describing the data source.

This lesson falls within `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`: applying Iterator for sequential traversal while understanding how `Iterable`, `Iterator`, `ListIterator`, and `Spliterator` support different traversal models. The focus here is determining which portion of data each traverser owns, how that portion is split, and the conditions required for parallel traversal to remain correct.

After this lesson, the learner can:

- Distinguish the purposes of `Iterator` and `Spliterator`.
- Explain the meaning of `trySplit()`, `estimateSize()`, and characteristics.
- Write a `Spliterator` capable of splitting a numeric range into non-overlapping segments.
- Choose a traversal approach suited to a data source and evaluate risks when a collection is modified during traversal.

## 1. From sequential traversal to data partitioning

An `Iterator<T>` typically provides two core operations:

- `hasNext()` indicates whether there are remaining elements to read.
- `next()` returns the next element and advances traversal state.

Calling code does not need to know whether elements live in an array, a linked list, or a custom structure. It only works against the traversal contract. That is the core benefit of the Iterator pattern: decoupling traversal algorithms from data organization.

However, a single iterator represents one sequential stream of traversal. To divide work across multiple tasks, the system needs to know how to split the source into separate regions of data. `Spliterator<T>` (splittable iterator), introduced in Java 8, fulfills that need. It both traverses elements and can split off part of the remaining data into another spliterator.

| Aspect | `Iterator<T>` | `Spliterator<T>` |
|---|---|---|
| Primary purpose | Sequential traversal | Traversing and partitioning a source |
| Reading elements | `hasNext()`, `next()` | `tryAdvance()`, `forEachRemaining()` |
| Splitting data | No standard split operation | `trySplit()` |
| Size | Not provided | `estimateSize()`, `SIZED` characteristic |
| Parallel processing | Must manually organize splitting and synchronization | Underlying mechanism for parallel streams |
| Element modification | Some iterators support `remove()`; `ListIterator` also has `add()`, `set()` | Provides no source-modification operations |

`Iterable<T>` provides `iterator()` and, since Java 8, `spliterator()`. Standard collections generally provide spliterators tailored to their storage structure. Therefore, when using `list.parallelStream()`, applications rarely need to write a custom spliterator.

## 2. The partitioning contract of Spliterator

The most important methods of `Spliterator<T>` are:

- `boolean tryAdvance(Consumer<? super T> action)`: processes at most one next element. Returns `true` if an element was processed, `false` if traversal is exhausted.
- `void forEachRemaining(Consumer<? super T> action)`: processes all remaining elements.
- `Spliterator<T> trySplit()`: attempts to split the remaining data into two non-overlapping regions. Returns a new spliterator covering one region, or `null` if no further split is possible.
- `long estimateSize()`: estimates the number of remaining elements. If the `SIZED` characteristic is present and the source has not been altered to change size, this value is exact.
- `int characteristics()`: returns a bitmask of flags describing ordering, sizing, and other source properties.

For an ordered (`ORDERED`) source, the spliterator returned by `trySplit()` covers elements preceding the portion that the current spliterator continues to manage. For example, a spliterator covering `[0, 8)` may split into:

- A new spliterator covering `[0, 4)`.
- The original spliterator continuing to cover `[4, 8)`.

The two ranges are disjoint, their union equals the original range, and element order is preserved when the source is ordered. The contract does not require every split to halve exactly. A source can split into roughly equal sizes, by tree branches, by partitions, or by another strategy. When no useful split remains, `trySplit()` returns `null`.

A good split produces chunks with reasonably balanced workloads at low splitting cost. Arrays and index ranges typically split quickly by computing a midpoint. Linked lists can take significant effort to find a split point, so having `trySplit()` does not automatically mean effective parallelism.

## 3. Characteristics must be declared accurately

Characteristics are declarations about the data source that streams and traversal algorithms can use for optimization. Declare a flag only when the source's contract truly guarantees it.

| Characteristic | Meaning and consequence |
|---|---|
| `ORDERED` | Elements have a defined encounter order. For an ordered source, the split-off prefix precedes the remaining portion. |
| `DISTINCT` | No two elements are duplicates under the source's equality definition. |
| `SORTED` | Encounter order follows a sorted order; `getComparator()` returns the comparator, or `null` for natural order. |
| `SIZED` | Remaining size can be known exactly via `estimateSize()`, provided no interference alters the source. |
| `SUBSIZED` | Spliterators created from subsequent `trySplit()` calls are also `SIZED` and `SUBSIZED`. |
| `NONNULL` | Source guarantees it will not yield `null` elements. |
| `IMMUTABLE` | Source structure cannot be modified during traversal. |
| `CONCURRENT` | Source permits concurrent updates per its own contract without external locking to protect traversal. |

The `SIZED` and `SUBSIZED` flags are especially helpful for work partitioning. When every split knows its exact element count, the framework has better information for scheduling and combining results. Do not declare `SUBSIZED` just because the initial spliterator is `SIZED`; every split-off part must also satisfy that condition.

`ORDERED` describes element encounter order; it does not mean parallel tasks will execute in that order. In a parallel stream, `forEach()` may run actions in any order. When results must be emitted in encounter order, `forEachOrdered()` can be used, though enforcing order can reduce parallelism.

`CONCURRENT` and `IMMUTABLE` are not interchangeable either. An immutable source does not change structure during traversal. A concurrent source permits concurrent updates and defines how traversal observes those updates. This flag does not guarantee that mutable objects inside the elements are themselves thread-safe.

## 4. Example: Spliterator for an integer range

An integer range from `from` to `toExclusive` is easy to split: each element is determined by index without scanning preceding elements. The following example implements `Spliterator<Integer>` for a non-negative range. On each split, the new spliterator receives the first half of the remaining range; the current instance keeps the second half.

```java
import java.util.Objects;
import java.util.Spliterator;
import java.util.function.Consumer;
import java.util.stream.StreamSupport;

public final class RangeParallelSum {
    static final class IntRangeSpliterator
            implements Spliterator<Integer> {
        private int current;
        private final int fence;

        IntRangeSpliterator(int from, int toExclusive) {
            if (from < 0 || toExclusive < from) {
                throw new IllegalArgumentException("Invalid range");
            }
            this.current = from;
            this.fence = toExclusive;
        }

        @Override
        public boolean tryAdvance(Consumer<? super Integer> action) {
            Objects.requireNonNull(action);
            if (current >= fence) {
                return false;
            }

            int value = current++;
            action.accept(value);
            return true;
        }

        @Override
        public Spliterator<Integer> trySplit() {
            int remaining = fence - current;
            if (remaining < 2) {
                return null;
            }

            int middle = current + remaining / 2;
            IntRangeSpliterator prefix =
                    new IntRangeSpliterator(current, middle);
            current = middle;
            return prefix;
        }

        @Override
        public long estimateSize() {
            return (long) fence - current;
        }

        @Override
        public int characteristics() {
            return Spliterator.ORDERED
                    | Spliterator.SIZED
                    | Spliterator.SUBSIZED
                    | Spliterator.NONNULL
                    | Spliterator.IMMUTABLE;
        }
    }

    public static void main(String[] args) {
        long sum = StreamSupport
                .stream(new IntRangeSpliterator(0, 1_000_000), true)
                .mapToLong(Integer::longValue)
                .sum();

        System.out.println(sum); // 499999500000
    }
}
```

The design decisions in this example have specific meanings:

1. The constructor accepts only a non-negative range whose end is not less than its start. This also prevents `fence - current` from overflowing within this class.
2. `tryAdvance()` increments `current` exactly once after passing the element to the action. When `current == fence`, no elements remain.
3. `trySplit()` returns `null` when fewer than two elements remain. When splittable, it creates the prefix `[current, middle)` and updates `current` so the existing object manages `[middle, fence)`.
4. `estimateSize()` always returns the exact remaining element count. Every created split uses the same rule, so `SIZED` and `SUBSIZED` are valid.
5. `NONNULL` is valid because each element is an `int` value boxed into an `Integer`. `IMMUTABLE` is valid because the numeric range does not depend on a collection that could be mutated during traversal.

The `true` argument in `StreamSupport.stream(..., true)` requests a parallel stream. The framework can call `trySplit()` repeatedly to create work chunks. The `sum()` result is combined from those chunks. Parallel streams are not guaranteed to always run faster: for small datasets, the cost of splitting work and combining results can outweigh the benefit of concurrent execution.

## 5. Using Spliterator with collections and parallel streams

For built-in collections, prefer the spliterator provided by the collection because it understands the underlying data structure. Example:

```java
import java.util.Arrays;
import java.util.List;

public class ParallelExample {
    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(1, 2, 3, 4, 5, 6);

        long total = values.parallelStream()
                .mapToLong(Integer::longValue)
                .sum();

        System.out.println(total); // 21
    }
}
```

For a large collection, the framework can partition data regions using the collection's spliterator. Keep these points in mind when writing pipelines:

- Functions passed to `map`, `filter`, and `reduce` should be non-interfering with the source and avoid shared mutable state updated concurrently by multiple threads.
- The combining function in `reduce` must be associative so the result does not depend on how chunks are grouped. To collect results, use appropriate collectors rather than mutating a shared collection manually.
- `forEach()` does not guarantee order in a parallel stream. Use `forEachOrdered()` when output order is a business requirement.
- Choose parallel processing when the workload is large enough and per-element computation is substantial. Measure on realistic data and environments.

## 6. Collection modifications during traversal

Splittability does not automatically create safety when a collection is modified. Distinguish three situations:

**Sources that do not permit concurrent updates.** For standard collections such as `ArrayList`, iterators and spliterators typically use a fail-fast mechanism to detect certain structural changes made outside traversal. Applications may encounter `ConcurrentModificationException`, but this is a best-effort bug-detection mechanism, not a synchronization lock and not a guarantee to catch every data race. Do not rely on this exception to protect correctness.

**Sources that permit concurrent updates.** For example, `ConcurrentHashMap` iterators and spliterators are weakly consistent, and its spliterator declares `CONCURRENT`. Traversal does not require external locking per the collection's contract and does not fail fast merely due to concurrent updates. Traversal results may observe some updates occurring during traversal; it is not a consistent single-point-in-time snapshot.

**Pipelines that mutate the source being traversed.** Avoid adding, removing, or changing source structure inside stream operations. For sources without a `CONCURRENT` contract, doing so violates the stream's non-interference requirement and can produce incorrect results or runtime errors. Even when the source is concurrent, rely only on behavior guaranteed by the collection's documentation. Nor does `CONCURRENT` make mutable fields inside individual elements automatically thread-safe across threads.

If you need conditional modification of a collection, consider dedicated operations like `removeIf()`, creating a new result collection, or using an iterator supporting `remove()` in a sequential loop. With `ListIterator`, you can use `add()`, `set()`, and `remove()` per its contract. `Spliterator` focuses on traversal and splitting and provides no element update API.

## 7. Choosing Iterator or Spliterator?

Choose `Iterator` when the algorithm needs sequential step-by-step control, stateful early stopping, or element removal via `Iterator.remove()` if supported by the implementation. Choose `ListIterator` when bidirectional traversal or in-place updates following the list contract are needed.

Choose `Spliterator` when building a data source for the Stream API, partitioning data for parallel streams, or accurately describing source ordering, size, and characteristics. For standard collections, use the built-in spliterator. Implement a custom one only when the source is a custom structure or the default splitting strategy is unsuitable.

When designing a custom spliterator, answer these questions:

1. Does every element belong to exactly one split partition without being dropped or duplicated?
2. If the source is ordered, do the split parts preserve encounter order?
3. Does `trySplit()` produce reasonably balanced chunks at acceptable cost?
4. Does `estimateSize()` accurately reflect remaining elements?
5. Does every declared characteristic hold true for the source throughout traversal?
6. Can the source change during traversal, and what is the modification handling contract?

## 8. Testing edge cases

A spliterator must be tested under both sequential traversal and splitting. A test suite should cover:

| Case | What to verify |
|---|---|
| Empty range | `tryAdvance()` returns `false`, `estimateSize()` is 0, and `trySplit()` returns `null`. |
| Single element | Read exactly once; cannot be split into two non-empty parts. |
| Two elements | Can be split into two parts; each part contains exactly one element. |
| Odd element count | Both parts have nearly equal sizes; no element is lost at the midpoint. |
| Repeated splits | Final partitions are non-overlapping and their union equals the full source. |
| Traversing after split | Each part can be traversed independently; overall order is reconstructed accurately for `ORDERED` sources. |
| Size tracking | `estimateSize()` decreases accurately after `tryAdvance()`; sub-splits satisfy `SIZED` and `SUBSIZED` if declared. |
| Exhausted state | Repeated `tryAdvance()` calls after exhaustion continue returning `false`. |
| Invalid action | `tryAdvance(null)` throws `NullPointerException` per contract. |
| Source updates | Behavior matches declared characteristics and source contract; do not assume all spliterators are fail-fast or concurrent. |

An important check is comparing full sequential traversal output against the combined output obtained after recursively splitting partitions. For ordered sources, concatenating prefix then remainder partitions must reconstruct the exact original sequence. For aggregations, compare sequential and parallel results across varied input sizes, including empty, single-element, and odd counts.

When testing `SUBSIZED`, do not test only the root spliterator. Continue calling `trySplit()` on sub-splits and verify every generated part still has an exact size. When testing characteristics, verify actual source behavior as well; misdeclaring flags can cause frameworks to optimize under false assumptions.

## Conclusion

`Iterator` represents sequential traversal while hiding storage structure. `Spliterator` extends that idea with source partitioning, size estimation, and characteristic declarations so the Stream API can plan parallel execution. Split quality and accuracy of the source contract determine both efficiency and traversal correctness. Before enabling parallel streams, verify that the source splits well, the pipeline does not interfere with the source, and declared characteristics match actual behavior.
