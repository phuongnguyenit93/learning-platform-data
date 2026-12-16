# `hasNext()`: Observing Element Availability Without Advancing the Cursor

In Java, `Iterator<E>` separates checking whether more data exists from retrieving the next element. `hasNext()` answers the question of **whether the traversal has an element left to read**; `next()` returns the element and advances the traversal. This separation allows client code to check the condition before fetching data without accidentally skipping an element.

This contract is especially important when implementing a custom iterator, wrapping another iterator, or reading data lazily. A check may be called multiple times before retrieving an element; those checks must not alter the element that the subsequent `next()` call will return, provided the underlying data source has not changed in a way that affects traversal.

After this lesson, you will be able to:

- Explain the meaning of `hasNext()` in the `Iterator<E>` contract.
- Distinguish checking traversal availability from consuming an element.
- Write an iterator whose `hasNext()` remains stable when called repeatedly.
- Recognize element-skipping bugs caused by reading data inside `hasNext()` without buffering.
- Test empty iterators, iterators with remaining elements, `null` elements, and exhausted states.

## 1. `hasNext()` Answers a Question; It Does Not Retrieve an Element

The `Iterator<E>` interface defines two core operations:

| Method | Role | Effect on traversal |
| --- | --- | --- |
| `hasNext()` | Indicates whether there are elements left to traverse | Does not make the next element count as already returned to client code |
| `next()` | Returns the next element | Consumes that element and advances the traversal |

By Java's contract, `hasNext()` returns `true` if the iteration has more elements; in other words, if the source does not change, the next call to `next()` can return an element rather than throwing `NoSuchElementException`. If no elements remain, `hasNext()` returns `false`.

Example:

```java
Iterator<String> iterator = names.iterator();

if (iterator.hasNext()) {
    String firstName = iterator.next();
    process(firstName);
}
```

`hasNext()` only decides whether `next()` should be called. If the iterator still has data, calling `hasNext()` once or multiple times before `next()` must keep the same next element that client code will receive. If the source is stable and the iterator is positioned before element `A`, the following sequence of calls must return the same check result and then retrieve `A`:

```java
iterator.hasNext(); // true
iterator.hasNext(); // still true
iterator.hasNext(); // still true
String value = iterator.next(); // still element A
```

This rule should not be interpreted as a requirement that the method perform no internal work at all. An iterator reading a file, decoding data, or wrapping another source may need to read ahead and store an element in a buffer. What must be preserved is the **observable position of the iterator**: the prepared element must remain intact for `next()` to return. The following section shows how to do that.

## 2. Visualizing the Cursor Between Elements

A helpful mental model is to view the iterator's cursor as sitting between two elements. When a new iterator is created, the cursor is before the first element. `hasNext()` observes whether an element exists to the right of the cursor; `next()` returns the element on the right and moves the cursor past that element.

```text
List:            [ A ] [ B ] [ C ]
                   ^
New cursor:      before A

hasNext()  -> true     (cursor still before A)
hasNext()  -> true     (cursor still before A)
next()     -> A        (cursor moves between A and B)
hasNext()  -> true     (cursor still before B)
next()     -> B        (cursor moves between B and C)
next()     -> C        (cursor is after C)
hasNext()  -> false
```

This model clearly distinguishes two kinds of operations: state inspection and state transition. `hasNext()` does not move the logical cursor past the next element. `next()` performs that transition step.

With `ListIterator<E>`, the same perspective is also helpful. `hasNext()` checks ahead of the cursor; `hasPrevious()` checks behind it. The inspection methods do not alter the position indices observed by `nextIndex()` and `previousIndex()`. `next()` and `previous()` move the traversal position.

## 3. Common Bug: Reading an Element in `hasNext()` and Discarding It

An easy mistake when writing an iterator is calling the underlying source's `next()` inside `hasNext()` to inspect the next element, without saving that element. When client code calls `next()`, the source has already moved past the element that should have been returned.

Incorrect example:

```java
final class BrokenIterator<E> implements Iterator<E> {
    private final Iterator<E> source;

    BrokenIterator(Iterator<E> source) {
        this.source = source;
    }

    @Override
    public boolean hasNext() {
        if (!source.hasNext()) {
            return false;
        }
        source.next(); // Consumed the element without keeping it
        return source.hasNext();
    }

    @Override
    public E next() {
        return source.next();
    }
}
```

If the initial source is `[A, B, C]`, the first `hasNext()` call consumes `A`. Then `next()` returns `B`, causing `A` to be skipped. If `hasNext()` is called multiple times, the iterator can skip even more elements. As a result, client code no longer observes the sequence of data provided by the source.

Another variant of the same mistake is incrementing an index inside `hasNext()`:

```java
// Wrong: each check advances the index.
public boolean hasNext() {
    return ++index < elements.length;
}
```

An inspection method must not advance the logical cursor on its own. If reading an element ahead of time is necessary to decide whether data exists, that element must be saved and returned when `next()` is called.

## 4. Lookahead with Buffering: A Valid Implementation

An iterator wrapping another source may need to know the next element in advance. For example, a filter must read past non-matching elements to find the first element that satisfies a condition. In this case, the iterator can consume the underlying source internally, provided it stores the found element in a buffer. Subsequent calls to `hasNext()` check the buffer instead of reading further.

The example below wraps an iterator and holds at most one pre-read element:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class BufferedLookaheadIterator<E> implements Iterator<E> {
    private final Iterator<E> source;
    private boolean prepared;
    private E nextElement;

    public BufferedLookaheadIterator(Iterator<E> source) {
        this.source = source;
    }

    @Override
    public boolean hasNext() {
        if (!prepared && source.hasNext()) {
            nextElement = source.next();
            prepared = true;
        }
        return prepared;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        E result = nextElement;
        nextElement = null;
        prepared = false;
        return result;
    }
}
```

The two fields `prepared` and `nextElement` work together to distinguish two states:

- `prepared == false`: the buffer does not hold an element yet. `hasNext()` can query the source and read ahead one element if the source has data.
- `prepared == true`: the buffer holds the next element. `hasNext()` simply returns `true` without reading further from the source; `next()` retrieves the buffered element and clears the prepared state.

Here, the source iterator has already advanced when `hasNext()` reads ahead. However, the wrapping iterator has not returned that element to client code yet; the element stays in the buffer until `next()` is called. Thus, the logical cursor of the wrapping iterator still upholds the contract. A separate boolean field is also critical: `null` can be a valid element, so you cannot rely solely on `nextElement == null` to represent an empty buffer.

Usage example:

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> data = Arrays.asList("An", "Binh", "Chi");
Iterator<String> iterator =
    new BufferedLookaheadIterator<>(data.iterator());

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true, does not read again
System.out.println(iterator.next());    // An
System.out.println(iterator.next());    // Binh
```

This example class does not implement `remove()`, so it retains the default unsupported-removal behavior of `Iterator`. If a wrapping iterator wants to support `remove()`, the design must clearly specify which element the removal affects when the buffer holds a lookahead element. You should not blindly delegate `remove()` to the source because the last element returned by the source may still be sitting in the buffer rather than having been returned by the wrapping iterator to the client.

## 5. `hasNext()` in Loops and Java APIs

A `while` loop expresses the exact roles of both methods:

```java
Iterator<Integer> iterator = numbers.iterator();

while (iterator.hasNext()) {
    Integer number = iterator.next();
    process(number);
}
```

Each iteration checks whether an element remains before retrieving it. When `hasNext()` returns `false`, the loop terminates and does not call `next()` again. This is also the underlying mechanism that the `for-each` loop uses when iterating over an `Iterable`.

Java also provides `forEachRemaining(Consumer<? super E>)` on `Iterator`. This method processes the remaining elements of the iterator. The interface's default implementation uses the iterator's traversal operations; a concrete implementation may also override this method. Whether using a `while` loop, `for-each`, or `forEachRemaining`, consuming code must still respect the order and state provided by the iterator.

There is no need to call `hasNext()` twice just to be extra sure. A single check right before `next()` is normally sufficient. However, calling `hasNext()` repeatedly must not lose elements; this is a required property of a properly implemented iterator.

## 6. Changing Sources and the Limits of the Promise

The repeatability rule holds under the condition that the data source does not change in a way that affects traversal. If the collection is modified while the iterator is active, the outcome depends on that iterator's policy:

- Fail-fast iterators of many standard collections may throw `ConcurrentModificationException` when detecting structural modifications outside the iterator.
- Snapshot iterators continue to see a snapshot of the data taken when created; subsequent changes do not alter the element sequence of that traversal.
- Weakly consistent iterators may reflect some modifications according to the concurrent collection's policy.

Therefore, you should not write tests requiring `hasNext()` to always return the same result while another thread is mutating the source. Check the specific collection's contract and do not treat `hasNext()` as a synchronization lock. Merely checking whether an element remains does not protect the data from changing immediately after the check.

A situation to watch out for is:

```java
if (iterator.hasNext()) {
    // The source could be modified here if another actor exists.
    E element = iterator.next();
}
```

With a concurrently mutable source, `hasNext()` returning `true` does not create an atomic transaction guaranteeing that `next()` will succeed afterward. If an application needs that guarantee, it must use synchronization or a collection with an appropriate access policy.

## 7. Testing the `hasNext()` Contract

Tests should focus on what client code can observe: calling `hasNext()` repeatedly does not lose elements; `next()` returns the exact next element; when the source is exhausted, `hasNext()` returns `false` and `next()` throws `NoSuchElementException`.

Example using JUnit 5 and the lookahead iterator above:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BufferedLookaheadIteratorTest {
    @Test
    void callingHasNextMultipleTimesDoesNotSkipElements() {
        List<String> data = Arrays.asList("An", "Binh", "Chi");
        Iterator<String> iterator =
            new BufferedLookaheadIterator<>(data.iterator());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("Binh", iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nullElementsAreStillTraversed() {
        List<String> data = Arrays.<String>asList(null, "B");
        Iterator<String> iterator =
            new BufferedLookaheadIterator<>(data.iterator());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void emptySourceAndExhaustedState() {
        Iterator<String> iterator = new BufferedLookaheadIterator<>(
            Collections.<String>emptyList().iterator()
        );

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

When writing your own test suite for another iterator, include the following cases:

- Calling `hasNext()` once and multiple times while elements remain.
- Calling `next()` after one or more `hasNext()` calls and confirming the exact next element is received.
- Traversing through the last element, then confirming `hasNext()` returns `false`.
- Calling `hasNext()` multiple times on an empty or exhausted iterator.
- Calling `next()` when exhausted and asserting `NoSuchElementException`.
- Using `null` elements if the source permits them to ensure buffer state is not confused with an element value.
- If the iterator performs lookahead, confirming each element is returned exactly once and in the exact source order.

Do not test implementation details such as the number of source lookahead reads unless that read count is part of the public contract. What iterator users rely on is the observable sequence of elements and the terminal state, not how buffering is stored internally.

## 8. Implementation Self-Review Checklist

Before finishing a custom `Iterator<E>`, ask yourself:

1. When elements remain, does `hasNext()` return `true`?
2. When no elements remain, does `hasNext()` return `false`?
3. Does calling `hasNext()` repeatedly preserve the element that the subsequent `next()` will return?
4. If lookahead is needed, is the element buffered so it is not lost?
5. Does `next()` throw `NoSuchElementException` when the iterator is exhausted?
6. Does the buffer state distinguish “no element yet” from a valid element whose value is `null`?
7. Does behavior when the source changes match the iterator policy published by the class?

The essence of `hasNext()` is allowing consuming code to observe whether traversal can continue without consuming the next element. When this contract is upheld, loops can check the condition cleanly while lookahead or buffering details remain encapsulated inside the iterator.
