# Building Filtering and Concatenating Iterators with a Contract Test Suite

Iterators allow client code to traverse sequentially without knowing whether data is stored in a list, a file, a database, or another source. By combining multiple iterators, we can create a new stream of elements without gathering all data into an intermediate collection. By wrapping them with a filtering iterator, client code receives only elements matching a condition.

This practice exercise builds two composable iterators: `FilteringIterator` to filter elements by a predicate and `ConcatIterator` to concatenate multiple sources in order. Then, we compose a lazy pipeline from the two iterators and verify the contract with JUnit. The focus is on ordering, laziness, buffer state, exhaustion behavior, and composing small components into a predictable API.

## 1. Defining the Contract Before Implementation

Before writing code, agree on the observable behavior of each iterator. Different implementations may use different internal structures, but they must uphold the contract that client code depends on.

For both iterators, the core rules are:

- `hasNext()` returns `true` when another element can be retrieved via `next()`.
- Calling `hasNext()` multiple times before a `next()` call must not skip or alter the next element.
- `next()` does not require the caller to invoke `hasNext()` first.
- When no elements remain, `next()` throws `NoSuchElementException`.
- The order of returned elements must be clearly defined.
- State and buffers belong to each individual iterator; never share a stateful iterator across independent traversals.

Both implementations in this lesson choose not to support `remove()`. This keeps the contract simple and avoids accidentally deleting the wrong source element when an outer wrapping iterator has read ahead or skipped elements. If an API needs to support removal, it must explicitly define which element counts as the last returned element and how the operation forwards to the source.

## 2. Implementing `FilteringIterator`

`FilteringIterator` takes a source iterator and a `Predicate`. It pulls candidates from the source until it finds a matching element. Because `hasNext()` may be called multiple times before `next()`, the iterator needs to hold the found candidate in a single-element buffer.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<? extends T> source;
    private final Predicate<? super T> predicate;

    private boolean nextReady;
    private boolean finished;
    private T nextItem;

    public FilteringIterator(
            Iterator<? extends T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (nextReady || finished) {
            return;
        }

        while (source.hasNext()) {
            T candidate = source.next();
            if (predicate.test(candidate)) {
                nextItem = candidate;
                nextReady = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return nextReady;
    }

    @Override
    public T next() {
        prepareNext();
        if (!nextReady) {
            throw new NoSuchElementException();
        }

        T result = nextItem;
        nextItem = null;
        nextReady = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Removing through a filtering iterator is not supported");
    }
}
```

Three state fields have distinct meanings:

- `nextReady` indicates that the buffer currently holds a valid element.
- `nextItem` holds that element itself. Do not use `nextItem != null` to check the buffer because `null` can be a valid element if the predicate accepts it.
- `finished` records that the source is exhausted. Once this flag is set, the iterator does not need to query the source again.

`prepareNext()` is the only place that advances the source. If an element is already buffered, the method returns immediately. Thus, consecutive `hasNext()` calls do not re-run the predicate on the same candidate. When `next()` consumes the element, the buffer flag is reset so the next call can locate a new element.

Suppose the source is `[1, 2, 3, 4, 5]` and the predicate keeps even numbers. The first `hasNext()` checks `1`, then `2`, buffers `2`, and returns `true`. Calling `hasNext()` again still returns `true` without checking `3`. `next()` returns `2`; only the subsequent preparation continues with `3`.

The predicate should behave consistently and avoid side effects. Searching for an element may occur inside `hasNext()`, so even a single check call may run the predicate multiple times. If the predicate throws an exception, the candidate has already been pulled from the source iterator; the wrapping iterator cannot automatically put that candidate back. This is part of the failure behavior that should be documented if the predicate can fail.

## 3. Implementing `ConcatIterator`

Concatenation in order means consuming the first source completely before moving to the second source, continuing until the final source. For example, concatenating `[1, 2]`, `[]`, and `[3, 4]` produces `[1, 2, 3, 4]`.

The concatenating iterator does not need to copy elements. It only holds the list of source iterators and the index of the current source:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ConcatIterator<T> implements Iterator<T> {
    private final List<Iterator<? extends T>> sources;
    private int sourceIndex;

    public ConcatIterator(
            List<? extends Iterator<? extends T>> sources) {
        Objects.requireNonNull(sources, "sources");

        this.sources = new ArrayList<>(sources.size());
        for (Iterator<? extends T> source : sources) {
            this.sources.add(Objects.requireNonNull(source, "source"));
        }
    }

    @Override
    public boolean hasNext() {
        while (sourceIndex < sources.size()) {
            if (sources.get(sourceIndex).hasNext()) {
                return true;
            }
            sourceIndex++;
        }
        return false;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return sources.get(sourceIndex).next();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Removing through a concatenating iterator is not supported");
    }
}
```

`hasNext()` skips exhausted sources by incrementing `sourceIndex`. If the current source has elements remaining, it returns immediately. If all sources are exhausted, the index reaches the end of the list and subsequent checks return `false`.

The constructor copies the list of iterator references and checks that each element is non-null; it does not copy the data inside the sources. The list of source iterators is fixed after object creation, while each source iterator retains its own data mutation rules. A concatenating iterator cannot turn unsafe sources into thread-safe or immutable sources on its own.

Concatenating in order differs from merging sorted sources. With concatenation, every element of source A appears before any element of source B. If the requirement is to combine multiple sorted sequences into one sequence that remains ascending, a merge algorithm comparing the head elements of active sources—typically using a priority queue—is needed. Do not refer to these two behaviors by the same contract.

## 4. Composing Iterators into a Lazy Pipeline

The two iterators can be nested directly. The example below concatenates two integer sources and filters even numbers:

```java
import java.util.Iterator;
import java.util.List;

Iterator<Integer> joined = new ConcatIterator<>(List.of(
        List.of(1, 2, 3).iterator(),
        List.of(4, 5, 6).iterator()
));

Iterator<Integer> evenNumbers =
        new FilteringIterator<>(joined, number -> number % 2 == 0);

while (evenNumbers.hasNext()) {
    System.out.println(evenNumbers.next());
}
```

The output is `2`, `4`, `6`. `ConcatIterator` only reads the next source once the current source is exhausted. `FilteringIterator` only reads as many candidates as needed to find the next result. No intermediate result collection holds all the data.

The pipeline can be represented as an `Iterable` so each call to `iterator()` creates fresh traversal state, provided the component sources can also create fresh iterators:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<Iterable<? extends Integer>> groups = List.of(
        List.of(1, 2, 3),
        List.of(4, 5, 6)
);

Iterable<Integer> allNumbers = () -> {
    List<Iterator<? extends Integer>> iterators = new ArrayList<>();
    for (Iterable<? extends Integer> group : groups) {
        iterators.add(group.iterator());
    }
    return new ConcatIterator<>(iterators);
};

Iterable<Integer> evenNumbers = () ->
        new FilteringIterator<>(allNumbers.iterator(), n -> n % 2 == 0);
```

Now, each call to `evenNumbers.iterator()` creates a new concatenating iterator and a new filtering iterator. This supports multiple traversals if the inner `Iterable` instances are re-traversable. If a component is only a single-use source such as a consumed iterator, a closed stream, or a non-reopenable cursor, the outer `Iterable` wrapper cannot turn it into a multi-pass source.

Note that the two iterators above only manage element traversal. If a real source iterator owns a file, cursor, or connection, a resource-closing contract must be designed separately and propagated through the pipeline. Never assume a `break` or exhausting the concatenated iterator automatically closes all underlying sources.

## 5. Cost and Laziness Analysis

Let `N` be the total number of elements across all sources, and `M` be the number of elements accepted by the filter, with `M <= N`.

| Component | Work | General Cost |
|---|---|---|
| `ConcatIterator` | Checks and consumes each source in order | `O(N + S)` where `S` is the number of sources |
| `FilteringIterator` | Tests each candidate with the predicate at most once | `O(N × C_p)` where `C_p` is predicate cost |
| Concat-then-filter pipeline | Concatenates and filters on demand when the caller requests results | `O(S + N × (C_s + C_p))` with source cost `C_s` |
| Auxiliary memory | List of source iterators and single-element buffer | `O(S)` for concatenation and `O(1)` for filtering |

These expressions assume source iterator operations have stable cost. For remote sources, `C_s` may include I/O or network latency. A single `hasNext()` call on the filtering iterator may scan past many non-matching elements; the total number of elements checked across the entire traversal still does not exceed the number of source elements if each source adheres to the iterator contract.

Laziness means not performing unnecessary work ahead of time. It does not mean every `hasNext()` call is fast or side-effect-free. With an expensive predicate or a blocking source, finding the next match can incur high latency. Therefore, measure both total consumption time and per-element lookup latency.

## 6. Building a Contract Test Suite

Contract tests focus on the behavior every iterator must uphold, rather than checking internal structures such as flag names or how the buffer is stored. We can write a shared test helper accepting an iterator factory and an expected result list:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.function.Supplier;

final class IteratorContractAssertions {
    private IteratorContractAssertions() {
    }

    static void assertIteratorContract(
            Supplier<Iterator<Integer>> factory,
            List<Integer> expected) {
        Iterator<Integer> iterator = factory.get();
        List<Integer> actual = new ArrayList<>();

        while (iterator.hasNext()) {
            assertTrue(iterator.hasNext(),
                    "Repeated hasNext must preserve the next element");
            actual.add(iterator.next());
        }

        assertEquals(expected, actual);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Applying the shared contract to each implementation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class IteratorContractTest {
    @Test
    void filteringIteratorSatisfiesContract() {
        IteratorContractAssertions.assertIteratorContract(
                () -> new FilteringIterator<>(
                        List.of(1, 2, 3, 4).iterator(), n -> n % 2 == 0),
                List.of(2, 4)
        );
    }

    @Test
    void concatIteratorSatisfiesContract() {
        IteratorContractAssertions.assertIteratorContract(
                () -> new ConcatIterator<>(List.of(
                        List.of(1, 2).iterator(),
                        Collections.<Integer>emptyIterator(),
                        List.of(3, 4).iterator()
                )),
                List.of(1, 2, 3, 4)
        );
    }

    @Test
    void filteringDoesNotEvaluateBufferedElementAgain() {
        AtomicInteger predicateCalls = new AtomicInteger();
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 2, 3).iterator(),
                n -> {
                    predicateCalls.incrementAndGet();
                    return n % 2 == 0;
                }
        );

        assertTrue(iterator.hasNext());
        assertEquals(2, predicateCalls.get());

        assertTrue(iterator.hasNext());
        assertEquals(2, predicateCalls.get());

        assertEquals(2, iterator.next());
        assertEquals(2, predicateCalls.get());
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(8).iterator(), n -> true);

        assertEquals(8, iterator.next());
    }

    @Test
    void concatenationSkipsEmptySourcesAndPreservesSourceOrder() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
                Collections.<Integer>emptyIterator(),
                List.of(10, 20).iterator(),
                Collections.<Integer>emptyIterator(),
                List.of(30).iterator()
        ));

        assertEquals(List.of(10, 20, 30), drain(iterator));
    }

    @Test
    void concatDoesNotConsumeLaterSourceBeforeEarlierSourceEnds() {
        AtomicInteger firstCalls = new AtomicInteger();
        AtomicInteger secondCalls = new AtomicInteger();
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
                new CountingIterator<>(List.of(1), firstCalls),
                new CountingIterator<>(List.of(2), secondCalls)
        ));

        assertEquals(1, iterator.next());
        assertEquals(1, firstCalls.get());
        assertEquals(0, secondCalls.get());

        assertEquals(2, iterator.next());
        assertEquals(1, secondCalls.get());
    }

    @Test
    void filteringAndConcatenationComposeWithoutMaterializingResults() {
        Iterator<Integer> joined = new ConcatIterator<>(List.of(
                List.of(1, 2, 3).iterator(),
                List.of(4, 5, 6).iterator()
        ));
        Iterator<Integer> result =
                new FilteringIterator<>(joined, n -> n > 2 && n % 2 == 0);

        assertEquals(List.of(4, 6), drain(result));
    }

    private static List<Integer> drain(Iterator<Integer> iterator) {
        List<Integer> result = new java.util.ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
```

In a real project, place `assertIteratorContract` and `drain` in a test class or package-private utility class so test suites can reuse them. The example above illustrates JUnit 5; static assertion imports and Java imports must be placed at the top of the test file.

## 7. Extending Tests for Edge Cases

A shared contract test suite is the foundation. Each implementation also needs specific cases to uncover state bugs and source-composition bugs.

| Case | `FilteringIterator` | `ConcatIterator` |
|---|---|---|
| No source elements | Returns empty; `next()` throws `NoSuchElementException` | Empty source list yields empty result |
| No matching elements | Scans source once and keeps exhausted state | Not directly applicable |
| All elements match | Returns all elements in order | Returns all elements of each source in order |
| Multiple `hasNext()` calls | Does not re-evaluate buffered candidate | Does not skip elements in current source |
| Empty sub-source | Not directly applicable | Skips empty source and continues to next source |
| `null` element | Supported if predicate accepts it | Forwarded as a normal element |
| Predicate throws exception | Exception propagates; candidate already consumed from source | Not directly applicable |
| `remove()` | Throws `UnsupportedOperationException` per chosen contract | Throws `UnsupportedOperationException` per chosen contract |

Add tests confirming that constructors reject `null` sources or predicates, if that is the chosen API rule. For `ConcatIterator`, test a `null` source list and a `null` iterator element. For `FilteringIterator`, test an empty source, an always-`true` predicate, an always-`false` predicate, and a predicate receiving `null` when the source allows it.

If a source iterator wraps a collection with fail-fast behavior, test structural changes to that collection according to its own contract. Do not assert that every iterator must throw `ConcurrentModificationException`: fail-fast is only a best-effort bug-detection mechanism of some collections, not a synchronization or thread-safety guarantee.

## 8. Testing Laziness with an Observable Source

Testing only the final output is not enough to prove an iterator is lazy. An implementation could consume the entire source right in the constructor and still return the right output. Create a source iterator with a counter to observe how many times `next()` is called:

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;

final class CountingIterator<T> implements Iterator<T> {
    private final Iterator<T> delegate;
    private final AtomicInteger nextCalls;

    CountingIterator(List<T> values, AtomicInteger nextCalls) {
        this.delegate = values.iterator();
        this.nextCalls = nextCalls;
    }

    @Override
    public boolean hasNext() {
        return delegate.hasNext();
    }

    @Override
    public T next() {
        if (!delegate.hasNext()) {
            throw new NoSuchElementException();
        }
        nextCalls.incrementAndGet();
        return delegate.next();
    }
}
```

With source `[1, 2, 3, 4]` and a predicate keeping `2`, the first `hasNext()` of the filtering iterator only needs to read `1` and `2`. The counter must equal two; calling `hasNext()` again while the buffer is ready keeps the counter at two. After calling `next()` to retrieve `2`, only the next check reads further from the source.

For the concatenating iterator, a `CountingIterator` can be used for each source. While the first source still has elements, the second iterator should not be read yet. Only after the first source is exhausted does `ConcatIterator` query the next source. This is a direct test for laziness and source-transition order.

## 9. Integrating with Collections, Data Changes, and Multithreading

Both implementations hold references to source iterators. If the underlying collection changes during traversal, behavior depends on the source iterator. With `ArrayList`, certain structural modifications outside the iterator may cause the iterator to throw `ConcurrentModificationException` on the next operation. With other collections, rules may differ. A wrapping iterator should not hide or promise a consistency level the source does not provide.

Both `FilteringIterator` and `ConcatIterator` hold mutable state updated in `hasNext()` and `next()`. They are not thread-safe. Do not share the same instance across multiple threads without synchronization and a clear element-partitioning contract. Typically, each traversal should have its own iterator.

For `Iterable`, create a new iterator on every `iterator()` call. Creating an iterator once and returning the same instance for every traversal lets the consumed state of a previous pass affect later passes. Even when the wrapper creates a new iterator, component sources must also support creating new iterators to actually be re-traversable.

If component sources own resources such as files or cursors, clearly define who closes each source when the pipeline stops early. The two example classes in this lesson do not close sources and do not take ownership of closeable resources; that is a deliberate choice to focus on the element traversal contract. An API integrating resource-backed sources must extend the lifecycle contract, for instance with an `AutoCloseable` wrapper around the entire pipeline.

## 10. Workflow for Completing the Practice Exercise

When building a new iterator or composing existing iterators, follow this sequence:

1. Write down the observable contract: element order, exhaustion condition, `next()` behavior when exhausted, and whether `remove()` is supported.
2. Implement each iterator independently; keep state minimal and read from the source only when the next result is needed.
3. Combine sources with clear semantics such as sequential concatenation or sorted merge; do not conflate the two.
4. Test the shared contract using factories to reuse the same assertions across multiple implementations.
5. Separately test buffering, empty sources, sparse matches, `null` elements, predicate errors, and source-switching order.
6. Use a counting source to verify the constructor does not pre-consume data and repeated `hasNext()` calls do not over-read.
7. Clarify resource ownership and re-traversability before publishing an `Iterable` API or integrated pipeline.

When two iterators adhere to the contract and keep independent state, they can be composed into a lazy pipeline without knowing the underlying storage structures. A contract test suite protects shared behavior, while targeted tests prove laziness and source-concatenation order. This provides the foundation for extending iterators to real-world data sources while keeping the API simple and predictable.
