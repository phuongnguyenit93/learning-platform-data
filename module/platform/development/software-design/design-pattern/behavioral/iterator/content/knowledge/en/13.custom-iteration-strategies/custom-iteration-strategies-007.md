# Concatenating Multiple Iterators into a Single Continuous Sequence

In the **Designing Custom Iteration Strategies** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR` module, we build a composite iterator to join multiple traversals into one continuous sequence. Client code sees only a single `Iterator<T>`, even though data comes from multiple source iterators. This technique is useful when reading multiple result pages, data partitions, lists, or pre-split sources sequentially.

The core idea is keeping an ordered list of source iterators alongside an index indicating which iterator is currently active. Once the current iterator runs out of elements, the composite iterator advances to the next iterator. Empty iterators are skipped automatically; once all sources are exhausted, the composite iterator finishes as well.

## 1. When Do You Need to Concatenate Multiple Iterators?

Suppose an application receives data from three lists:

```java
List<String> morning = List.of("An", "Binh");
List<String> afternoon = List.of("Chi");
List<String> evening = List.of("Dung", "Ha");
```

To process all elements in morning, afternoon, then evening order, you could write three separate loops. However, that forces the client to know how many sources exist and repeat the same processing logic.

A composite iterator can join those source iterators into one traversal stream:

```text
Morning iterator:    An -> Binh -> end
Afternoon iterator:  Chi -> end
Evening iterator:    Dung -> Ha -> end

Composite iterator:  An -> Binh -> Chi -> Dung -> Ha -> end
```

The client simply calls `hasNext()` and `next()` just as with any ordinary iterator. Details of switching from one source to the next are hidden inside the composite iterator.

Real-world scenarios include:

- Concatenating multiple data pages loaded page by page.
- Traversing partitions or groups of records in order.
- Combining outputs from multiple filters or data sources.
- Sequentially reading multiple segments within a file or across files.
- Processing grouped lists without allocating a new giant list.

## 2. Operating Rules of a Composite Iterator

A `ConcatIterator<T>` needs to maintain two components:

1. A list of source iterators in the desired traversal order.
2. An index `currentIndex` identifying the active source iterator.

The two primary methods share these responsibilities:

- `hasNext()` checks the current source iterator. If that source is exhausted, it increments `currentIndex` and keeps checking subsequent sources until it finds an available element or reaches the end of the source list.
- `next()` calls `hasNext()` to guarantee an element exists, then retrieves the element from the current source iterator. If no elements remain in any source, it throws `NoSuchElementException`.

State illustration:

```text
Sources:       [A, B]    []    [C]    [D, E]
Index:           0        1      2       3

Initial:         ^
After A:          ^
After B:                   ^  (skips empty source)
After C:                           ^
After D:                           ^
After E:                                  end
```

`hasNext()` may advance the internal index past exhausted iterators, including empty ones. However, it never consumes an element from a source iterator that still has data. Therefore, calling `hasNext()` multiple times in a row never drops the next element.

## 3. Implementing `ConcatIterator<T>`

The example below accepts a list of source iterators and yields every element in turn. The class chooses not to support `remove()` to avoid defining deletion semantics across heterogeneous sources; calling it always throws `UnsupportedOperationException`.

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class ConcatIterator<T> implements Iterator<T> {
    private final List<Iterator<? extends T>> iterators;
    private int currentIndex;

    ConcatIterator(List<? extends Iterator<? extends T>> iterators) {
        this.iterators = List.copyOf(iterators);
    }

    @Override
    public boolean hasNext() {
        while (currentIndex < iterators.size()) {
            if (iterators.get(currentIndex).hasNext()) {
                return true;
            }

            // Current source is exhausted; advance to the next source.
            currentIndex++;
        }

        return false;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("All sources exhausted");
        }

        return iterators.get(currentIndex).next();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "ConcatIterator does not support element removal"
        );
    }
}
```

`List.copyOf()` creates an unmodifiable list containing the passed iterator references. It does not copy the internal state of those iterators. Each source iterator remains a stateful object and is consumed as `ConcatIterator` invokes `next()` on it.

`hasNext()` uses a `while` loop rather than checking only one iterator. That lets it skip one or more consecutive empty sources. Once `currentIndex` reaches `iterators.size()`, no sources remain to inspect and the result is `false`.

## 4. Using It to Concatenate Iterators

Clients construct the composite iterator by passing source iterators in order:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> morning = List.of("An", "Binh");
List<String> afternoon = List.of("Chi");
List<String> evening = List.of("Dung", "Ha");

Iterator<String> allNames = new ConcatIterator<>(List.of(
    morning.iterator(),
    afternoon.iterator(),
    evening.iterator()
));

List<String> result = new ArrayList<>();
while (allNames.hasNext()) {
    result.add(allNames.next());
}

System.out.println(result); // [An, Binh, Chi, Dung, Ha]
```

The composite iterator does not need to know whether the sources use `ArrayList`, `LinkedList`, or another data structure. It relies solely on the `Iterator<T>` contract. This applies the Iterator pattern to decouple traversal logic from how source data is organized.

## 5. Handling Empty Iterators and Consecutive Empty Iterators

An empty iterator is one whose `hasNext()` always returns `false`. A sequence of sources may contain empty iterators at the beginning, middle, end, or everywhere.

```java
Iterator<Integer> combined = new ConcatIterator<>(List.of(
    List.<Integer>of().iterator(),
    List.of(1, 2).iterator(),
    List.<Integer>of().iterator(),
    List.of(3).iterator(),
    List.<Integer>of().iterator()
));

while (combined.hasNext()) {
    System.out.println(combined.next());
}
```

Output:

```text
1
2
3
```

Empty iterators contribute no elements. `hasNext()` skips past them until it locates a source with a remaining element. If the list of sources is empty or all source iterators are empty, `hasNext()` returns `false` immediately and `next()` throws `NoSuchElementException`.

## 6. Creating `Iterable<T>` to Start Fresh Traversals

The `ConcatIterator<T>` above receives already-created iterators. Because each iterator advances in a single pass, once consumed they cannot rewind to the start. To support multiple traversals, store the sources as `Iterable<? extends T>` and create fresh iterators whenever a client calls `iterator()`.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class ConcatIterable<T> implements Iterable<T> {
    private final List<Iterable<? extends T>> sources;

    ConcatIterable(List<? extends Iterable<? extends T>> sources) {
        this.sources = List.copyOf(sources);
    }

    @Override
    public Iterator<T> iterator() {
        List<Iterator<? extends T>> cursors =
            new ArrayList<>(sources.size());

        for (Iterable<? extends T> source : sources) {
            cursors.add(source.iterator());
        }

        return new ConcatIterator<>(cursors);
    }
}
```

Usage example:

```java
List<Iterable<? extends String>> groups = List.of(
    List.of("An", "Binh"),
    List.of("Chi"),
    List.of("Dung", "Ha")
);

Iterable<String> allNames = new ConcatIterable<>(groups);

for (String name : allNames) {
    System.out.println(name);
}

// A new loop calls allNames.iterator() and starts from the first source.
for (String name : allNames) {
    System.out.println(name);
}
```

Re-iterability depends on each individual source. If a source provides only a single-use cursor or returns the same exhausted iterator on every `iterator()` call, `ConcatIterable` cannot recreate the data on its own. For repeatable sources like `List`, each pass gets fresh iterators and starts from the beginning.

## 7. Ordering, Duplicate Elements, and `null` Values

The composite iterator preserves the order of sources in the input list and the element order yielded by each source iterator. It does not sort, filter, or deduplicate elements.

For instance, if the first source returns `A`, `B` and the second returns `B`, `C`, the output is `A`, `B`, `B`, `C`. To remove duplicates, add a dedicated filtering layer or pass data through an ordering-appropriate `Set`.

`null` values are handled as ordinary elements whenever the source iterators permit returning `null`. `ConcatIterator` does not use `null` to mark the end; exhaustion is determined via `hasNext()`. This is important because `null` can be valid data in some collections.

The list of source iterators and the list of sources in `ConcatIterable` are created with `List.copyOf`, so the outer list of sources itself rejects `null`. Every source iterator or source iterable must be a valid non-null object.

## 8. Limitations of `remove()` and Source Modifications

`Iterator.remove()` is an optional operation. For a composite iterator, two design policies are common:

- Do not support removal and throw `UnsupportedOperationException`, as shown in this lesson's example.
- Support removal by tracking which source iterator yielded the most recent element and delegating `remove()` to that iterator.

The second policy requires tracking extra state: removal is allowed only after a successful `next()`; the same element cannot be removed twice; behavior must be defined if a source iterator does not support removal. If sources have differing policies, clients may see source-dependent exceptions. When the goal is simply joining data for reading, rejecting `remove()` keeps the contract simpler and more predictable.

The composite iterator also neither takes snapshots nor synchronizes its sources. If a source is a fail-fast iterator such as `ArrayList`'s iterator, external structural modification of that source can cause the next operation to throw `ConcurrentModificationException`. If a source has a weakly consistent or snapshot iterator, that source's behavior is preserved through the composite iterator.

When consistent results are needed, snapshot each source or take a unified snapshot before creating the composite iterator. When multiple threads read concurrently, each thread should create its own composite iterator if the sources support independent cursors. Do not share a stateful `ConcatIterator` across threads without proper synchronization.

## 9. Complexity and Runtime Characteristics

Suppose there are `k` source iterators and `n` total elements:

- Constructing `ConcatIterator` copies the list of source references at `O(k)` cost.
- Each source iterator is stepped past at most once when exhausted.
- Every element is returned once in source order, so total traversal cost is `O(k + n)` assuming constant-time operations on source iterators.
- Auxiliary memory of the composite iterator is `O(k)` to hold the source list and current index; it does not store all `n` elements.

`hasNext()` may inspect multiple empty iterators in a single call, but each exhausted source is skipped only once. Thus, the cost of stepping past sources is amortized across the entire traversal.

## 10. Testing Boundary Cases with JUnit 5

Tests should verify concatenation order, skipping empty sources, behavior when all sources are empty, repeated `hasNext()` calls, and errors when calling `next()` after exhaustion.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ConcatIteratorTest {
    @Test
    void concatenatesSourcesInOrderAndSkipsEmptyIterators() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
            List.<Integer>of().iterator(),
            List.of(1, 2).iterator(),
            List.<Integer>of().iterator(),
            List.of(3, 4).iterator()
        ));

        List<Integer> result = new ArrayList<>();
        iterator.forEachRemaining(result::add);

        assertEquals(List.of(1, 2, 3, 4), result);
    }

    @Test
    void emptySourceListHasNoElements() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of());

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void allEmptySourcesHaveNoElements() {
        Iterator<Integer> iterator = new ConcatIterator<>(List.of(
            List.<Integer>of().iterator(),
            List.<Integer>of().iterator()
        ));

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeTheNextElement() {
        Iterator<String> iterator = new ConcatIterator<>(List.of(
            List.of("An").iterator(),
            List.of("Binh").iterator()
        ));

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> iterator = new ConcatIterator<>(
            List.of(List.of(1).iterator())
        );

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void concatIterableCreatesANewCombinedIteratorForEachPass() {
        ConcatIterable<Integer> values = new ConcatIterable<>(List.of(
            List.of(1, 2),
            List.of(3)
        ));

        assertEquals(List.of(1, 2, 3), collect(values.iterator()));
        assertEquals(List.of(1, 2, 3), collect(values.iterator()));
    }

    private static <T> List<T> collect(Iterator<T> iterator) {
        List<T> result = new ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
```

These tests cover both empty and populated source chains. `repeatedHasNextDoesNotConsumeTheNextElement` is especially important: `hasNext()` may advance past exhausted sources, yet must never consume the next element. The last test confirms `ConcatIterable` starts fresh passes when underlying sources are re-iterable.

## 11. Checklist When Designing a Composite Iterator

- Keep source iterators in the exact order desired for output.
- Inside `hasNext()`, loop past all exhausted sources until an available element is found or the source list ends.
- Never call `next()` on a source iterator whose `hasNext()` returned `false`.
- Once all sources are exhausted, the composite iterator's `next()` must throw `NoSuchElementException`.
- Explicitly document whether `remove()` is supported or rejected.
- Do not assume the composite iterator takes snapshots, synchronizes sources, or alters source consistency policies.
- If multiple passes are required, store sources as `Iterable` and create fresh iterators on every `iterator()` call.
- Test empty source lists, interleaved empty sources, single sources, multiple sources, repeated `hasNext()`, and `next()` after exhaustion.

## Key Takeaways

Concatenating iterators combines sequential traversals into a single stream of elements. The composite iterator maintains a list of sources and a current index; `hasNext()` skips exhausted sources, while `next()` retrieves an element from the first source with remaining data. Ordering and modification policies of each source are preserved. When re-iteration is needed, provide an `Iterable` that creates fresh iterators for each source on every pass; if given already-created iterators, the combined traversal is likewise single-use.
