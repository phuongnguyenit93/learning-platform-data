# Advancing the Cursor in hasNext() Causes Skipped Elements

An iterator separates checking whether another element exists from retrieving the next element. `hasNext()` answers whether the next call to `next()` can return an element; `next()` is the operation that consumes the element and advances the traversal position. If a `hasNext()` implementation increments the cursor itself, every check can alter the position that `next()` will read. A repeated check, a `while` loop, or a `for-each` statement can then skip elements, return them out of order, or report exhaustion prematurely.

In the Iterator pattern, client code only needs to rely on the `Iterator` contract: `hasNext()` can be called multiple times before `next()`, and `next()` must return the next unconsumed element. When no elements remain, `next()` throws `NoSuchElementException`. This lesson analyzes the bug of advancing the cursor in `hasNext()`, how to design an index-based iterator, and how to handle data sources that require buffered lookahead.

## 1. Separating Responsibilities Between hasNext() and next()

The two methods have distinct responsibilities:

- `hasNext()` inspects traversal state and returns `true` or `false`. Calling it repeatedly before the next `next()` call must not discard the upcoming element.
- `next()` retrieves the next element, then updates the traversal position so the subsequent call moves to the element after it.

For example, for the list `[A, B, C]`, a correct iterator must maintain the following behavior:

| Operation | Result | Next element that `next()` will return |
|---|---|---|
| `hasNext()` | `true` | `A` |
| `hasNext()` again | `true` | `A` |
| `next()` | `A` | `B` |
| `hasNext()` | `true` | `B` |
| `next()` | `B` | `C` |
| `next()` | `C` | No elements remaining |
| `hasNext()` | `false` | No elements remaining |

The core point is that a call to `hasNext()` must not consume an element in a way observable to the caller. An iterator may read ahead from an underlying source to determine whether an element exists, but if it does so it must keep the read element in a buffer so `next()` still returns that exact element. Internal lookahead state must not lose elements under the public contract.

## 2. Common Mistake: Incrementing the Cursor in hasNext()

Suppose an iterator stores a list and a `cursor` index. The following implementation is buggy because `hasNext()` both checks and increments the index:

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class BrokenIterator<T> implements Iterator<T> {
    private final List<T> elements;
    private int cursor = -1;

    BrokenIterator(List<T> elements) {
        this.elements = elements;
    }

    @Override
    public boolean hasNext() {
        return ++cursor < elements.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return elements.get(cursor);
    }
}
```

With the list `[A, B, C]`, the following loop does not traverse correctly:

```java
Iterator<String> iterator = new BrokenIterator<>(List.of("A", "B", "C"));
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

The `hasNext()` call in the loop condition increments `cursor` to check the first element. Then `next()` calls `hasNext()` again and increments `cursor` a second time before fetching the element. Consequently, the iterator advances past one slot before returning data; in the case above, the first element is skipped. For a single-element collection, `hasNext()` in the loop condition returns `true`, yet the following `next()` call may throw `NoSuchElementException` because the second check pushed the cursor past the sole element.

This bug often appears when the author treats `hasNext()` as a "try advancing to" the next element. However, `hasNext()` is invoked by many kinds of client code: `while` loops, `for-each` loops, `forEachRemaining()`, or `next()` itself for state validation. A check method with a side effect that mutates the traversal position makes results depend on how many times and in what way the check is called.

Another variant that is equally wrong is incrementing the cursor even when only trying to answer whether data remains:

```java
@Override
public boolean hasNext() {
    if (cursor < elements.size()) {
        cursor++;
        return true;
    }
    return false;
}
```

If the caller invokes `hasNext()` twice in a row, the iterator has advanced two positions without returning a single element. When `next()` is called, the first element may already have been skipped. Even if a simple loop happens to work under one specific coordination between the two methods, the API is still broken because it fails the contract when a caller invokes `hasNext()` multiple times.

## 3. Implementing an Index-Based Iterator Properly

For a list supporting indexed access, the straightforward approach is for `hasNext()` to only compare the current index with the list size. `next()` checks whether an element remains, retrieves the element at the current index, and only then increments the index:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class IndexIterator<T> implements Iterator<T> {
    private final List<T> elements;
    private int cursor;

    IndexIterator(List<T> source) {
        this.elements = new ArrayList<>(source);
        this.cursor = 0;
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements");
        }
        return elements.get(cursor++);
    }
}
```

In this example, the constructor makes a shallow copy of the source list. That keeps the size and structure the iterator relies on from being altered by additions or removals on the original list after the iterator is created. The element objects themselves remain the same references; if a snapshot of each element's state is also needed, immutable objects or an appropriate copying strategy must be used.

If the source list is shared and may be modified concurrently while the copy is being made, the copy operation itself also needs to be protected by appropriate synchronization. Creating a snapshot does not by itself make a concurrently mutated source safe.

Here, `hasNext()` only reads `cursor` and `elements.size()`. It does not increment, decrement, or reset `cursor`. `next()` is the only place that consumes an element and advances the index. `next()` still checks state via `hasNext()`, because callers are permitted to call `next()` without calling `hasNext()` first.

The contract also requires throwing `NoSuchElementException` when elements are exhausted. Do not return `null` to indicate the end of data, because `null` can be a valid element in many collections. Using the contract exception clearly separates a `null` element value from an exhausted iterator state.

## 4. When hasNext() Must Read Ahead from the Data Source

Not every source supports indexed access or checking element existence without reading from the source. For example, an iterator wrapping a sequential stream may have to invoke the source's read method to find out whether further data exists. In that case, `hasNext()` may perform an internal lookahead read, but it must store the result in a buffer.

A general design uses two separate states:

- `ready`: the buffer currently holds a pre-read element.
- `finished`: the source has confirmed that no more data remains.

Do not rely on `nextItem == null` alone to determine whether the buffer holds data, because the source may contain `null` elements. The `ready` flag separates buffer state from element value:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class LookAheadIterator<T> implements Iterator<T> {
    private final Iterator<T> source;
    private T nextItem;
    private boolean ready;
    private boolean finished;

    LookAheadIterator(Iterator<T> source) {
        this.source = source;
    }

    @Override
    public boolean hasNext() {
        if (!ready && !finished) {
            if (source.hasNext()) {
                nextItem = source.next();
                ready = true;
            } else {
                finished = true;
            }
        }
        return ready;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements");
        }

        T result = nextItem;
        nextItem = null;
        ready = false;
        return result;
    }
}
```

When `hasNext()` is called for the first time, the iterator reads one element from `source` and sets `ready = true`. Subsequent `hasNext()` calls see `ready` is already set and return `true` without reading further from the source. When `next()` retrieves the buffered element, it clears the value and sets `ready = false`; only the next check will read the following element. If the source is exhausted, `finished` preserves the exhausted state so later checks continue returning `false`.

A point to distinguish: the wrapping iterator may have called `source.next()` inside `hasNext()`, meaning the underlying source's cursor has advanced. However, that element has been held in the buffer, so the logical cursor observed by the caller has not yet consumed the element. That is valid lookahead; discarding the newly read element without saving it is what constitutes the bug.

The example class above does not support removing elements from the source; `Iterator.remove()` throws `UnsupportedOperationException` by default. If the API needs to support `remove()`, you must design clear rules specifying that the removed element is the most recently returned one, and ensure removal does not mistakenly target the element sitting in the buffer. Do not arbitrarily add `remove()` to a lookahead iterator.

## 5. How the Bug Propagates to for-each and forEachRemaining()

A `for-each` loop over an `Iterable` object uses an iterator underneath. You can think of the construct:

```java
for (String value : values) {
    process(value);
}
```

as executing roughly equivalent to:

```java
for (Iterator<String> it = values.iterator(); it.hasNext(); ) {
    String value = it.next();
    process(value);
}
```

Therefore, a bug in `hasNext()` directly affects `for-each` loops. A caller may never invoke `hasNext()` manually yet still encounter skipped elements. The `forEachRemaining()` method also relies on iterator state and must consume each remaining element in order. If an iterator wrongly increments its cursor in `hasNext()`, these convenience traversal mechanisms can also skip elements or terminate early.

An `Iterable` should create a new iterator with independent initial state for each traversal pass, unless the API explicitly states that it supports only a single traversal. For example:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class NumberRange implements Iterable<Integer> {
    private final List<Integer> values;

    NumberRange(List<Integer> values) {
        this.values = new ArrayList<>(values);
    }

    @Override
    public Iterator<Integer> iterator() {
        return new IndexIterator<>(values);
    }
}
```

If `iterator()` returns the same iterator that was used previously, a second `for-each` loop may start at the end and see no elements. That is a different design bug related to shared iterator state; it requires separate testing against the requirement to create a fresh iterator per traversal.

## 6. Testing to Detect Cursor Movement in hasNext()

Tests should call `hasNext()` multiple times consecutively before calling `next()`. If you only use a `while (hasNext()) next()` loop, subtle bugs can be masked by how the two methods interact. Test the independent contract of each method directly.

The JUnit 5 example below verifies that repeated checks do not skip elements, and that `next()` still works without an immediately preceding `hasNext()` call:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class IndexIteratorTest {
    @Test
    void repeatedHasNextDoesNotSkipElements() {
        Iterator<String> iterator = new IndexIterator<>(List.of("A", "B", "C"));

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());

        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

In addition, the following test cases should be covered:

| Case | Expected outcome to verify |
|---|---|
| Empty list | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| Single-element list | Multiple `hasNext()` calls return `true` before `next()`; element is returned once |
| Multiple `hasNext()` calls before each `next()` | No elements are skipped or duplicated |
| Calling `next()` without calling `hasNext()` first | Still returns the next element; throws exception only if exhausted |
| Calling `hasNext()` after exhaustion | Always returns `false` |
| `null` element in a lookahead iterator | `hasNext()` still returns `true` when buffer holds `null`; `next()` returns `null` |
| Traversal with `for-each` | All elements appear once and in order |
| Calling `iterator()` twice on `Iterable` | Both iterators have independent traversal state if the API promises multi-pass support |

For a buffered iterator, also test that the source is read only once per element, even when `hasNext()` is called many times. You can use a counting source iterator that tracks how many times `next()` is invoked to verify there is no redundant lookahead.

## 7. Design Mistakes and How to Review

The following signs often indicate an iterator may drop elements:

- `hasNext()` contains expressions such as `cursor++`, `++cursor`, `index++`, or calls a function that consumes elements.
- `hasNext()` calls `next()` on a source iterator without saving the element read.
- Both `next()` and `hasNext()` update a shared cursor without clear responsibility boundaries.
- The "already read ahead" state is represented by `null`, causing a `null` element to be confused with an empty buffer.
- Tests only call `hasNext()` once before each `next()` and do not check repeated calls.
- `Iterable.iterator()` returns a shared iterator, causing a new traversal to inherit the previous pass's position.

When reviewing code, locate every point that mutates an index or source state. Ask explicitly which operation marks an element as "consumed", which operation only checks existence, and where a pre-read element is stored. For single-use sources, point out the flag or buffer structure ensuring data is not lost.

A correct iterator must preserve simple invariants: `hasNext()` does not alter the next observable element; each successful `next()` call returns one unconsumed element; once the iterator is exhausted, `hasNext()` returns `false` and `next()` throws `NoSuchElementException`. If lookahead is required, the buffer must preserve the element until `next()` returns it to the caller.

## 8. Self-Check Exercises

1. Given an iterator with `cursor = -1`, `hasNext()` performing `++cursor < size`, and `next()` calling `hasNext()` before returning `elements.get(cursor)`. Trace step by step on a three-element list and identify which elements are skipped.
2. Fix the iterator above so that `hasNext()` only inspects state and `next()` is the sole place incrementing the index after retrieving the element.
3. Write a test that calls `hasNext()` four times before `next()`. The test should verify the first element is still returned.
4. Replace the list with a sequential read-only source iterator. Design a buffer so `hasNext()` can read ahead without losing elements, even when an element is `null`.
5. Create an `Iterable` that can be traversed twice. Verify that each call to `iterator()` returns a new iterator starting from the first element.

When implementing the Iterator pattern, keep a clear boundary between checking and consuming. `hasNext()` answers whether elements remain, while `next()` advances the traversal position. For sources that require lookahead, keep the element in a buffer until returning it to the caller. This design keeps standard loops, `for-each`, and convenience traversal APIs consistent without dropping data.
