# Evaluating Iterator Creation Cost and Per-Step Traversal Cost

## Objectives

When applying the Iterator pattern, we often write a very short loop:

~~~java
for (String item : items) {
    process(item);
}
~~~

This concise syntax does not reveal how expensive it is to create the iterator, what operations each call to `hasNext()` and `next()` performs, or how many extra elements the underlying data structure must scan. Two collections containing the same \(n\) elements can still have significantly different traversal times and memory allocation levels.

This lesson belongs to the scope of SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR: applying Iterator for sequential traversal without coupling client code to internal storage representation. After this lesson, you will be able to:

- Separate iterator creation cost from the cost of each traversal step.
- Estimate costs for common collections in Java.
- Recognize hidden work such as finding the starting position, filtering, copying, or object allocation.
- Design `Iterator`, `Iterable`, and `ListIterator` with predictable behavior and cost.
- Measure performance and test edge cases, including when the collection is modified during traversal.

## 1. Modeling the Total Cost

A traversal pass typically consists of three parts:

1. Preparing the data or starting position.
2. Creating the iterator.
3. Iterating over the elements, checking whether more elements remain, and retrieving each element.

The time of a traversal pass can be modeled approximately as follows:

\[
T(n) = C_{\text{prepare}} + C_{\text{create iterator}}
      + \sum_{i=1}^{n}(C_{\text{hasNext},i}+C_{\text{next},i}+C_{\text{process},i})
\]

Where:

- \(n\) is the number of elements actually returned.
- \(C_{\text{create iterator}}\) is the cost of creating the iterator object and initializing its state.
- \(C_{\text{hasNext}}\) is the cost of checking whether another element remains.
- \(C_{\text{next}}\) is the cost of retrieving the next element and advancing the cursor.
- \(C_{\text{process}}\) is the work performed by the caller on each element.
- \(C_{\text{prepare}}\) is work that happens before the iterator starts traversing, such as copying, sorting, or building a data structure.

Distinguishing the first two types of cost is very important. `list.iterator()` may only create a small object in constant time, whereas the expression that built the list right before it might have copied thousands of elements. If you only measure the loop and omit the preparation step, you can misjudge the total operation the application actually performs.

If each step has a nearly constant cost \(c\), the total cost typically takes the form:

\[
T(n) \approx C_{\text{create iterator}} + n \cdot c
\]

For very short traversals, initialization cost can account for a large share. For long traversals, the repeated cost per element usually dominates. This is why you should measure iterator creation and the full traversal separately when analyzing performance.

Beyond time, also account for memory:

- A good sequential iterator typically holds only a few state fields, so it uses \(O(1)\) auxiliary memory.
- An iterator that copies the entire collection to build a snapshot requires \(O(n)\) memory and \(O(n)\) preparation time.
- If `next()` allocates a new object for every element, the traversal can allocate \(O(n)\) extra objects even though the iterator itself is a single object.

## 2. Cost of Operations in the API

### Iterable.iterator()

`Iterable<T>` describes an object that can provide an iterator. For collections that can be traversed multiple times, each call to `iterator()` typically creates a new iterator with an independent starting position.

An iterator usually stores minimal state: the current index, a reference to the current node, or a reference to the underlying data structure. Creating such an iterator is usually \(O(1)\), but this is not a universal complexity guarantee across all `Iterable` implementations.

You should not assume an iterator is always cheap. Determining the first element, seeking to a starting position, or creating a snapshot can increase initialization cost.

### hasNext()

`hasNext()` answers whether there are still elements to read. In a simple iterator, this operation merely compares an index against a bound or checks the next reference, so it costs \(O(1)\).

A good API keeps `hasNext()` free of observable side effects: calling it multiple times consecutively does not lose elements. However, a filtering iterator or a lazily loaded iterator may have to inspect multiple source elements before finding the next valid element. In that case, a single `hasNext()` call can cost more than constant time.

### next()

`next()` returns the next element and advances the iterator state. For arrays or linked lists, this operation is usually \(O(1)\). For iterators that filter, paginate, or compute values, the cost can depend on how many source elements must be inspected.

If no elements remain, `next()` must throw `NoSuchElementException`. Calling code should check `hasNext()` before calling `next()` when it does not already know for certain that the iterator has more elements.

### ListIterator

`ListIterator` adds backward traversal, index retrieval, insertion, replacement, and removal. These operations are convenient, but their cost depends on the list structure:

- Starting from the beginning of an `ArrayList` usually takes constant time.
- Creating a `ListIterator` at an index in the middle of a `LinkedList` needs to walk to the corresponding node, typically costing \(O(\min(k,n-k))\) for index \(k\).
- `remove()` or `add()` on an `ArrayList` may have to shift many elements.
- On a `LinkedList`, inserting or removing at the iterator's current position usually only updates a few links, though finding that position can still cost \(O(n)\).

Therefore, a `ListIterator` cannot be evaluated solely by the number of methods it provides. Both the underlying data structure and the starting position must be considered.

## 3. Cost Comparison Across Common Java Collections

The table below describes the typical behavior of common Java implementations. These are estimates for analysis and design; the `Iterator` contract does not mandate these exact complexities for every class. Implementation details can also vary across JDK versions.

| Structure | Iterator creation / finding start | Per-element step cost | Full traversal cost |
|---|---:|---:|---:|
| Array (`T[]`) | \(O(1)\) if array already exists | \(O(1)\) | \(O(n)\) |
| `ArrayList` | \(O(1)\) | \(O(1)\) | \(O(n)\) |
| `LinkedList` from start | \(O(1)\) | \(O(1)\) | \(O(n)\) |
| `LinkedList.listIterator(k)` | \(O(\min(k,n-k))\) to reach position | \(O(1)\) once positioned | \(O(n)\) if traversing all |
| `HashSet` / `HashMap` | May have to scan the table to find the first bucket | Depends on buckets and empty slots to skip | Typically \(O(\text{capacity}+n)\) |
| `TreeSet` / `TreeMap` | Typically \(O(\log n)\) to find the first element | \(O(1)\) amortized across the full traversal | \(O(n)\) once positioned |

Several points deserve careful reading:

**ArrayList:** The iterator holds an index and the recorded structural modification count. Retrieving the next element accesses the backing array by index, so each step usually has constant cost. Contiguous memory layout helps utilize the CPU cache effectively.

**LinkedList:** The iterator holds a reference to the current node and advances to the next node. Each step is also typically \(O(1)\), but nodes are scattered in memory. Pointer chasing can cause cache misses, so even though both are \(O(n)\), traversing a `LinkedList` is often slower than traversing an `ArrayList` in many practical situations. Using `get(i)` inside a loop on a `LinkedList` can even push the total cost to \(O(n^2)\); an iterator avoids re-walking nodes from the start at each step.

**HashSet and HashMap:** The iterator must locate populated buckets and skip empty ones. Thus, the full traversal time depends on both the number of elements and the hash table capacity. A very sparse table can incur significant scanning time even if the actual element count is small. You should not describe every `next()` call as strictly \(O(1)\) while ignoring bucket-scanning overhead.

**TreeSet and TreeMap:** A balanced tree structure must find the smallest element to begin, typically costing \(O(\log n)\). Once at the starting position, advancing to the next element has \(O(1)\) amortized cost over the entire traversal. Individual steps may traverse multiple tree links, yet the total number of link traversals remains linear in the number of elements.

The takeaway from this table is not to always pick the collection with the most \(O(1)\) entries. Consider total time, access patterns, memory contiguity, mutation frequency, and the semantics the application requires.

## 4. Implementing an Iterator with Predictable Cost

The following example creates an `Iterable` view over an existing array. Each call to `iterator()` creates a new iterator object; the iterator only stores the current index and a reference to the array.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ArrayView<T> implements Iterable<T> {
    private final T[] values;

    public ArrayView(T[] values) {
        this.values = Objects.requireNonNull(values);
    }

    @Override
    public Iterator<T> iterator() {
        return new Iterator<T>() {
            private int cursor = 0;

            @Override
            public boolean hasNext() {
                return cursor < values.length;
            }

            @Override
            public T next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return values[cursor++];
            }
        };
    }
}
~~~

We can analyze the cost of this example:

- Constructing `ArrayView` only stores a reference to the array: \(O(1)\).
- Calling `iterator()` allocates one iterator object and initializes `cursor`: \(O(1)\) time and \(O(1)\) auxiliary memory.
- Calling `hasNext()` compares the index with the array length: \(O(1)\).
- Calling `next()` checks bounds, reads one array slot, and increments the index: \(O(1)\).
- Traversing all \(n\) elements: \(O(n)\) time, \(O(1)\) auxiliary memory.

This example does not copy the array. Therefore, if other code modifies an array element before the iterator reads that position, the iterator will see the new value. This is a live-view semantic choice. If the API needs a snapshot, copying must be accounted for separately: creating a copy takes \(O(n)\) time and \(O(n)\) memory.

`ArrayView.iterator()` returns a new iterator on every call. Two iterators can be used independently:

~~~java
String[] names = {"An", "Bình", "Chi"};
ArrayView<String> view = new ArrayView<>(names);

Iterator<String> first = view.iterator();
Iterator<String> second = view.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
~~~

If an `Iterable` accidentally holds a single shared iterator and returns it on every call, two loops can advance each other's state. For a re-traversable data source, creating independent cursors is usually the natural expectation of API users.

## 5. Hidden Costs Often Overlooked

### Copying or Preparing Data

~~~java
List<String> copy = new ArrayList<>(source);
Iterator<String> iterator = copy.iterator();
~~~

`copy.iterator()` is usually cheap, but creating `copy` reads and copies \(n\) elements, taking \(O(n)\) time and \(O(n)\) memory. If you only need a single pass and do not need a snapshot, the copy may be unnecessary overhead. If you need a snapshot to isolate the traversal from external modifications, that cost can be a deliberate trade-off.

Similarly, sorting before traversal typically costs \(O(n\log n)\), and pre-filtering into a new collection typically costs \(O(n)\) time and potentially \(O(n)\) extra memory. Include these steps in the actual operation you are optimizing.

### Hash Table Capacity

A `HashSet` containing few elements but backed by a large internal table may have to scan many empty buckets. When analyzing, record both `size` and `capacity`; recording only the element count is not enough to explain traversal time.

### Per-Step Allocation

An iterator that allocates only one iterator object can still generate substantial garbage if `next()` creates a wrapper, tuple, or new copy for every element. If the API does not require fresh result objects, return the existing element or keep intermediate state lightweight.

### Lazy Filtering or Transformation During Traversal

Suppose an iterator skips elements that fail a condition. To return one matching element, it might have to read many source elements. In that case, the cost per returned element is not necessarily constant. Count the total number of source elements inspected, rather than only counting the elements received by the caller.

### Removing Elements During Traversal

`Iterator.remove()` can have different costs depending on the structure. Removing from an `ArrayList` generally requires shifting trailing elements; repeated removals can increase total cost sharply. With `LinkedList`, removing the current node once the iterator is positioned there usually only requires updating links. If an algorithm removes many elements, measure the removal operations as well, not just `next()`.

## 6. Collection Mutation and Concurrent Traversal

Performance is only one part of iterator quality. The API must clearly specify what happens when the collection changes during traversal.

Many standard Java collection iterators use a fail-fast mechanism. If the collection is structurally modified outside the operations permitted by the iterator, the iterator may throw `ConcurrentModificationException`. This mechanism helps detect certain programming bugs, but it is best-effort only; it must not be used as a synchronization lock or thread-safety guarantee. Checking the modification count usually adds a small constant cost per step, though details depend on the implementation.

Some concurrent collections have different semantics:

- `CopyOnWriteArrayList`'s iterator reads over a snapshot of the array at the time the iterator was created. Creating the iterator typically just grabs a reference to the snapshot array, while write operations must copy the array and can cost \(O(n)\).
- `ConcurrentHashMap`'s iterator is weakly consistent: it may reflect some changes that occur during traversal, is not a fixed snapshot, and does not behave like a typical fail-fast iterator.

When designing a custom iterator, answer these questions clearly:

- Does the iterator read live data or a snapshot?
- Are modifications to existing elements reflected during the traversal?
- Are additions or removals during traversal supported?
- Is `remove()` supported, and is it restricted to one call per `next()`?
- Can multiple threads share the iterator or concurrently modify the collection?

Do not claim an iterator is thread-safe merely because it does not throw `ConcurrentModificationException`. If multiple threads need to traverse concurrently, choose an appropriate data structure and synchronization semantics.

## 7. Measuring Performance Properly

Timing a loop with a single `System.nanoTime()` run is usually unreliable for very short operations. The JIT compiler may optimize code after many runs; results are also affected by GC, CPU caches, system load, and how the data was initialized.

For Java, JMH is a suitable choice for writing microbenchmarks. The example below separates iterator creation from creating and traversing the entire list:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class IteratorCostBenchmark {
    @Param({"10", "1000", "100000"})
    public int size;

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            values.add(i);
        }
    }

    @Benchmark
    public Iterator<Integer> createOnly() {
        return values.iterator();
    }

    @Benchmark
    public long createAndTraverse() {
        Iterator<Integer> iterator = values.iterator();
        long sum = 0;

        while (iterator.hasNext()) {
            sum += iterator.next();
        }

        return sum;
    }
}
~~~

In this example:

- `@Setup(Level.Trial)` prepares the data outside the timed benchmark section.
- `createOnly()` measures creating the iterator and returning the result for JMH to consume.
- `createAndTraverse()` measures iterator creation together with a complete traversal pass; the sum is returned so the traversal work has an observable result.
- `@Param` helps compare small, medium, and large lists.

When reading the results, do not divide `createAndTraverse()` time by `size` and treat that as the exact cost of a single `next()` call. That division only yields a coarse average of the entire operation, including iterator creation, loop condition checks, and summation. To compare costs across implementations, run with the same data sizes, the same JDK, the same JMH configuration, and multiple forks; observe how time scales with \(n\), allocation rates, and GC. Data initialization must stay outside the measured region if the goal is to measure the iterator.

A useful measurement workflow:

1. Define the question: do you need to measure iterator creation, full traversal, partial traversal, or traversal with removal?
2. Prepare the same data and collection state before the measured section.
3. Use multiple input sizes to observe how cost grows with \(n\).
4. Have the benchmark return a result or use `Blackhole` to avoid dead-code elimination.
5. Run warm-up, multiple iterations, and multiple forks using an appropriate JMH configuration.
6. Compare timing, allocation rate, and GC; re-verify against the application's realistic workload.

Unit tests should verify behavior and edge cases. Do not put assertions like "must finish within 2 ms" in regular unit tests because timings depend on the execution environment.

## 8. Checking API Quality and Edge Cases

Before concluding that an iterator is both correct and efficient, verify:

- **Empty collection:** `hasNext()` returns `false`; calling `next()` must throw `NoSuchElementException`.
- **Single element:** returns the exact element once, then finishes.
- **Repeated `hasNext()` calls:** do not skip or consume elements.
- **Two iterators on the same source:** each iterator has its own cursor if the API promises independent traversal.
- **`ListIterator` positions:** test index `0`, `size`, and out-of-bounds indices.
- **`remove()`:** test calling before `next()`, calling twice consecutively, and calling after the collection has been modified.
- **Collection modifications:** verify the chosen semantics, such as fail-fast, live view, or snapshot.
- **Concurrent traversal:** test with concurrent data structures if the application is multithreaded; do not infer thread safety from a single successful run.

API quality also shows in how predictably users can anticipate cost. Method names and documentation should indicate which operations might scan data, copy a snapshot, or reposition a cursor. If `hasNext()` can perform a long search, document it clearly or redesign it so callers are not caught off guard.

## 9. How to Make Optimization Decisions

When a traversal is slow, identify the dominant cost first:

- If the data is very small and traversed repeatedly, the cost of creating many iterators or allocating objects may matter.
- If the data is large, the total step count, cache locality, and work inside `next()` usually matter more.
- If the collection is sparse, hash table bucket-scanning overhead may explain the traversal time.
- If using `LinkedList`, traverse with an iterator instead of calling `get(i)` in a loop.
- If a snapshot is needed to isolate against external modifications, accept and measure the copying cost.
- If the iterator filters or transforms data, count the source elements actually inspected and the objects allocated.

Big-O complexity helps identify how an algorithm scales with data size, but it does not capture constant time factors, cache misses, allocations, or GC. Two traversals that are both \(O(n)\) can still differ substantially in practice. Use complexity analysis to form hypotheses, benchmarks to test hypotheses, and tests to ensure iterator semantics are not broken during optimization.
