# Filtering Iterator Without Materializing an Intermediate Collection

A filtering iterator returns only elements that satisfy a condition while preserving their order of appearance in the source. Clients can traverse the results like a normal collection, without gathering elements into a new list before traversal begins.

In Java, this strategy can be implemented with a wrapper around a source iterator. The filtering iterator locates the next matching element when the client calls `hasNext()` or `next()`, caches it temporarily, and returns it only when requested. This approach is commonly known as lazy iteration: it processes just enough data to satisfy the current traversal step.

This lesson covers how to design `FilteringIterator<E>`, manage the lookahead buffer, preserve the `Iterator` contract, handle edge cases, and write tests without creating an intermediate collection.

## 1. The Problem of Filtering During Traversal

Suppose a source contains the numbers:

~~~text
[3, 8, 5, 12, 7, 20, 9]
~~~

The client wants only the even numbers. A straightforward approach often builds a result list:

~~~java
List<Integer> evenNumbers = new ArrayList<>();

for (Integer value : source) {
    if (value % 2 == 0) {
        evenNumbers.add(value);
    }
}

for (Integer value : evenNumbers) {
    process(value);
}
~~~

This approach is easy to understand, but it traverses the source once to build the list and then traverses the list again. Extra memory grows with the number of retained elements. If the source is large or results are only consumed once, storing the entire result set can be unnecessary.

A filtering iterator lets you write:

~~~java
Iterator<Integer> even = new FilteringIterator<>(
    source.iterator(),
    value -> value % 2 == 0
);

while (even.hasNext()) {
    process(even.next());
}
~~~

The observed output is still `[8, 12, 20]`, in exact source order. However, the iterator holds only a single matching element waiting to be returned, rather than storing all results.

## 2. Design Principles of FilteringIterator

A filtering iterator coordinates three components:

- **Source iterator:** sequentially supplies the original elements.
- **Predicate:** decides which elements to keep.
- **Lookahead buffer:** holds the next matching element so `hasNext()` can answer without losing the element.

Minimum state typically consists of:

| Field | Role |
|---|---|
| `source` | Original iterator being wrapped. |
| `predicate` | Condition for selecting elements. |
| `nextElement` | Matching element already found but not yet returned. |
| `nextReady` | Indicates the buffer currently holds a valid element. |
| `exhausted` | Indicates the source is exhausted and no more matching elements can be found. |

Do not use `null` as the "no element yet" sentinel, because the source may contain `null` and the predicate may accept it. The `nextReady` flag separates buffer state from data values, enabling `null` elements to be handled properly.

The filtering iterator does not need to know whether the source is an array, a linked list, or a custom iterator. It depends solely on the `Iterator<E>` contract.

## 3. Why Is a Lookahead Buffer Needed?

`hasNext()` must answer whether a next matching element exists. To answer, the filtering iterator may have to read and skip several source elements that fail the predicate.

Example:

~~~text
Source:      3   8   5   12   7   20   9
Predicate:   x   ✓   x    ✓   x    ✓   x

When client calls hasNext():
- reads 3, discards it
- reads 8, keeps it in the buffer
- returns true

Buffer: 8
Source continues from element 5
~~~

If `hasNext()` read element 8 and discarded it, the subsequent `next()` call could no longer return 8. Therefore, the iterator must hold the matching element until the client actually calls `next()`.

The buffer also makes `hasNext()` repeatable: calling it multiple times in a row still returns `true` and keeps the pending element intact. Only `next()` consumes the buffered element.

## 4. Implementing FilteringIterator

The following example implements a general-purpose filtering iterator. `prepareNext()` searches for the next matching element if the buffer is currently empty. It stops immediately upon finding a match or when the source runs out.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<E> source;
    private final Predicate<? super E> predicate;

    private E nextElement;
    private boolean nextReady;
    private boolean exhausted;

    public FilteringIterator(
            Iterator<E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (nextReady || exhausted) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextElement = candidate;
                nextReady = true;
                return;
            }
        }

        exhausted = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return nextReady;
    }

    @Override
    public E next() {
        prepareNext();

        if (!nextReady) {
            throw new NoSuchElementException();
        }

        E result = nextElement;
        nextElement = null;
        nextReady = false;

        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "FilteringIterator does not support remove()."
        );
    }
}
~~~

Note the following points:

1. The constructor validates that `source` and `predicate` are non-null so invalid inputs fail immediately upon iterator creation.
2. `prepareNext()` does nothing if the buffer already holds an element or the source is exhausted.
3. The loop reads source elements one by one. Non-matching elements are skipped; a matching element is stored in the buffer.
4. `hasNext()` only prepares and checks the buffer; it does not return the element to the client.
5. `next()` also calls `prepareNext()`, because clients are permitted to call `next()` directly without calling `hasNext()` first.
6. When no matching elements remain, `next()` throws `NoSuchElementException`.
7. `remove()` is explicitly unsupported and throws `UnsupportedOperationException`.

The `exhausted` flag avoids polling the source iterator repeatedly once depletion is confirmed. The `nextReady` flag ensures a found element is not lost when clients invoke `hasNext()` multiple times.

## 5. State Transitions Across Calls

Given source `[3, 8, 5, 12]` and an even-number predicate, the state evolves as follows:

| Call | Source Elements Inspected | Buffer After Call | Result |
|---|---|---|---|
| `hasNext()` | 3 discarded, 8 kept | 8 | `true` |
| `hasNext()` | None read | 8 | `true` |
| `next()` | None read | Empty | 8 |
| `hasNext()` | 5 discarded, 12 kept | 12 | `true` |
| `next()` | None read | Empty | 12 |
| `hasNext()` | Source exhausted | Empty | `false` |
| `next()` | No data left | Empty | Throws `NoSuchElementException` |

This table shows that `hasNext()` may advance the source iterator, yet does not lose the matching element it found. The element is consumed from the buffer only when `next()` returns it to the client.

This is why `hasNext()` should not be written by calling `source.next()` and returning only a boolean. The located element must be retained so the next `next()` call returns that exact element.

## 6. Providing FilteringIterable for Use in for-each

If you want clients to use a `for-each` loop, create a wrapper implementing `Iterable<E>`. Each time `iterator()` is called, the wrapper creates a fresh filtering iterator over the source iterator.

~~~java
import java.util.Iterator;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterable<E> implements Iterable<E> {
    private final Iterable<E> source;
    private final Predicate<? super E> predicate;

    public FilteringIterable(
            Iterable<E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    @Override
    public Iterator<E> iterator() {
        return new FilteringIterator<>(source.iterator(), predicate);
    }
}
~~~

Usage:

~~~java
List<Integer> numbers = Arrays.asList(3, 8, 5, 12, 7, 20, 9);

Iterable<Integer> evenNumbers = new FilteringIterable<>(
    numbers,
    value -> value % 2 == 0
);

for (Integer value : evenNumbers) {
    System.out.println(value);
}
// 8
// 12
// 20
~~~

The wrapper neither copies the source list nor creates a result list. It only holds references to the source and the predicate. Each iterator has its own buffer, so two independent traversals do not share cursor state or pending elements.

This assumes the source is an `Iterable` capable of supplying a new iterator for each traversal. If the underlying source actually supports only single-pass reading, the wrapper cannot automatically turn it into a repeatable source.

## 7. Laziness and Predicate Evaluation Timing

The filtering iterator performs work on demand when the client requests data. Constructing a `FilteringIterator` does not need to read any source elements yet. Searching begins when the client calls `hasNext()` or `next()`.

Example:

~~~java
Iterator<Integer> filtered = new FilteringIterator<>(
    numbers.iterator(),
    value -> {
        System.out.println("Checking: " + value);
        return value > 10;
    }
);

System.out.println("Iterator created");
// No elements have been checked yet.

if (filtered.hasNext()) {
    System.out.println(filtered.next());
}
~~~

When `hasNext()` is called, the predicate is applied sequentially to elements until a match is found or the source is exhausted. When `next()` retrieves the buffered element, the predicate is not run again for that element.

Consequently, each source element is tested at most once during a single pass of this iterator. If the client stops iterating early, remaining elements are never read or tested.

The predicate should be a pure check without side effects and must not mutate the source collection. Because predicate evaluation occurs inside `hasNext()` or `next()`, clients should not assume those two methods merely inspect state without performing work.

If the predicate throws an exception after the source iterator has already returned an element, that element has been consumed from the source. The example filtering iterator does not retain state to retry the predicate. Design predicates so they do not throw during normal flow, or explicitly define an error policy if the domain can raise exceptions.

## 8. Combining Multiple Filter Conditions

Multiple predicates can be combined using `Predicate` default methods such as `and()`, `or()`, and `negate()`.

~~~java
Predicate<Integer> positive = value -> value > 0;
Predicate<Integer> even = value -> value % 2 == 0;
Predicate<Integer> lessThanHundred = value -> value < 100;

Predicate<Integer> accepted =
    positive.and(even).and(lessThanHundred);

Iterator<Integer> filtered = new FilteringIterator<>(
    numbers.iterator(),
    accepted
);
~~~

This composition keeps the filtering iterator needing only a single predicate. Business rules are built externally and passed to the constructor.

For multi-step filtering, you can also wrap filtering iterators repeatedly:

~~~java
Iterator<Integer> positive = new FilteringIterator<>(
    numbers.iterator(),
    value -> value > 0
);

Iterator<Integer> even = new FilteringIterator<>(
    positive,
    value -> value % 2 == 0
);
~~~

Each wrapper only needs to understand the `Iterator` contract. This composition can read clearly when each filtering stage has its own meaning. For long filter chains, a single combined predicate can be simpler and avoid multiple wrapper layers.

## 9. Why Does the Example Not Support remove()?

`Iterator.remove()` is an optional operation. The filtering iterator above explicitly throws `UnsupportedOperationException` because lookahead searching can advance the source iterator past the element just returned.

Example:

1. Client calls `next()` and receives element 8.
2. Client calls `hasNext()`.
3. The filtering iterator reads ahead in the source, skips 5, and buffers 12.
4. If `remove()` simply delegated to `source.remove()`, the source iterator might delete 12, even though the client intended to delete 8.

Thus, naively forwarding `remove()` breaks the contract regarding the most recently returned element once lookahead occurs.

You can design a filtering iterator that supports removal by keeping extra state and strictly controlling when the source iterator advances. However, you must ensure:

- Only the element most recently returned by the filtering iterator's `next()` is deleted.
- An element already prefetched and sitting in the buffer is not deleted.
- At most one removal is allowed per successful `next()` call.
- After removal, the iterator still maintains valid state for locating subsequent elements.
- If the source iterator does not support removal, the wrapper propagates `UnsupportedOperationException` per the contract.

When the task only needs filtering and reading, explicitly declaring the iterator read-only is simpler and safer. If the domain requires removal, design and test removal state separately rather than forwarding mechanically.

## 10. Source Modification and Fail-Fast Behavior

A filtering iterator does not eliminate the source's modification policy. If the source iterator is fail-fast, the filtering iterator will receive an exception from the source when reading continues after an unauthorized structural change.

~~~java
List<Integer> source = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);

Iterator<Integer> filtered = new FilteringIterator<>(
    source.iterator(),
    value -> value % 2 == 0
);

source.add(6); // Structural modification after creating source iterator.

filtered.hasNext(); // May throw ConcurrentModificationException
~~~

The filtering iterator should not catch `ConcurrentModificationException` and continue as if the source were still consistent. Let the source's policy propagate to the client.

If the source is a snapshot iterator, the filtering iterator simply filters over that snapshot. If the source is a weakly consistent iterator, filtered results reflect whatever the source iterator observes. The wrapper does not upgrade the source's consistency guarantees.

## 11. Time Complexity and Memory

Suppose the source has `n` elements and `k` elements match the predicate:

- The total number of predicate evaluations is at most `n` in a full traversal.
- Full traversal time is `O(n)` assuming constant-time predicate evaluation.
- Extra memory used by the filtering iterator is `O(1)`, excluding the source and predicate.
- A single `hasNext()` call can take `O(n)` if it has to skip many non-matching elements.
- If the next matching element is right at the front, `hasNext()` can complete in `O(1)`.

Comparison with creating an intermediate collection:

| Criterion | Intermediate Collection | FilteringIterator |
|---|---|---|
| When filtering happens | Typically filters everything before results are used | Filters on demand during traversal |
| Extra memory | `O(k)` | `O(1)` for filter state |
| Source traversal | Once to build results, then results traversed again | Once in iterator order |
| Early termination | Usually already filtered everything beforehand | Yes; unneeded tail is never read |
| Multiple passes over results | Yes, if the result collection is kept | Depends on whether the source can create new iterators |
| Random access to results | Possible if using a `List` | No; sequential traversal only |

A filtering iterator fits when the client processes sequentially and does not need to keep the whole result set. An intermediate collection fits when results are reused multiple times, accessed by index, sorted, or shared independently of the source.

## 12. Testing Boundary Cases

Tests should verify both the filtered output and the iterator contract.

| Case | Expected Result |
|---|---|
| Empty source | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| No elements match predicate | Traverses to end of source and returns `false` |
| All elements match | Returns all elements in source order |
| Multiple consecutive non-matching elements | Skips them and locates the next matching element |
| Calling `hasNext()` multiple times | Does not drop the buffered element |
| Calling `next()` without calling `hasNext()` | Still returns the next matching element properly |
| Predicate accepts `null` | Can return `null` elements thanks to the `nextReady` flag |
| Calling `next()` after exhaustion | Throws `NoSuchElementException` |
| Calling `remove()` | Throws `UnsupportedOperationException` under this design |
| Fail-fast source modified externally | Source iterator's exception propagates |

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.function.Predicate;

import org.junit.jupiter.api.Test;

class FilteringIteratorTest {
    @Test
    void returnsOnlyMatchingElementsInSourceOrder() {
        List<Integer> source = Arrays.asList(3, 8, 5, 12, 7, 20);
        Iterator<Integer> iterator = new FilteringIterator<>(
            source.iterator(),
            value -> value % 2 == 0
        );

        List<Integer> actual = new ArrayList<>();
        while (iterator.hasNext()) {
            actual.add(iterator.next());
        }

        assertEquals(Arrays.asList(8, 12, 20), actual);
    }

    @Test
    void repeatedHasNextDoesNotConsumeBufferedElement() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(1, 2, 3).iterator(),
            value -> value % 2 == 0
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(2), iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(1, 2, 4).iterator(),
            value -> value > 1
        );

        assertEquals(Integer.valueOf(2), iterator.next());
        assertEquals(Integer.valueOf(4), iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void emptySourceHasNoNextElement() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            new ArrayList<Integer>().iterator(),
            value -> true
        );

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void noMatchingElementExhaustsSource() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(1, 3, 5).iterator(),
            value -> value % 2 == 0
        );

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullCanBeAValidBufferedElement() {
        List<String> source = Arrays.asList(null, "An", null);
        Predicate<String> isNull = value -> value == null;

        Iterator<String> iterator = new FilteringIterator<>(
            source.iterator(),
            isNull
        );

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> iterator = new FilteringIterator<>(
            Arrays.asList(2, 4).iterator(),
            value -> true
        );

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
~~~

The most important test is calling `hasNext()` repeatedly before `next()`, since that is where elements are easily dropped due to improper buffer management.

## 13. Filtering Iterator Completion Checklist

Before using a filtering iterator in an application, verify:

1. Source iterator and predicate are validated as non-null at construction time.
2. The buffer uses a separate flag to distinguish "no element yet" from a valid `null` element.
3. `prepareNext()` does not read more when an element is already in the buffer.
4. Each source element is tested at most once during a single pass.
5. Repeated `hasNext()` calls do not lose a previously found matching element.
6. `next()` prepares data if needed and throws `NoSuchElementException` when exhausted.
7. The `remove()` policy is explicitly documented; do not forward removal to the wrong element after prefetching.
8. The predicate does not mutate the source collection or rely on side effects dependent on invocation count.
9. The source's fail-fast, snapshot, or weakly consistent policy is preserved.
10. Tests cover empty source, no matches, all matches, `null`, repeated `hasNext()`, and `next()` after exhaustion.

A filtering iterator decouples element selection criteria from the collection's storage structure. With a lookahead buffer and clear state management, clients receive only matching elements on demand, preserve source order, and avoid allocating an intermediate collection holding all results.
