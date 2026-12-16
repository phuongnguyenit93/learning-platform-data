# Testing Repeated `hasNext()` Calls Without Altering Traversal Results

## Lesson Objectives

The **hasNext()** method indicates whether the iterator has another element to return. This check is frequently called multiple times before retrieving an element: a loop may check it in its condition, debugging code may check it again, or a helper component may call **hasNext()** to decide whether to continue processing.

A properly designed iterator must keep its traversal position unchanged when only **hasNext()** is called. If the data source has not changed and no operation advances the iterator, repeated calls must yield the same answer; the element subsequently returned by **next()** must still be the original next element.

The Iterator pattern enables client code to traverse elements sequentially without knowing the internal storage structure. Therefore, stable behavior of **hasNext()** is an important requirement so that `for-each` loops, `while` loops, and iterator-consuming components can interoperate safely.

After this lesson, you will be able to:

- Explain why calling **hasNext()** multiple times must not lose or skip elements.
- Distinguish checking whether elements remain from retrieving and advancing to the next element.
- Implement **hasNext()** for array-based iterators, linked-list iterators, and filtering iterators.
- Use a buffer to support look-ahead without consuming elements from the external iterator's perspective.
- Design tests for call sequences involving **hasNext()**, **next()**, **remove()**, and data exhaustion.
- Recognize the limits of stability when a collection changes or is accessed concurrently.

The examples use Java 11 or later. The tests use JUnit 5.

## 1. Role of `hasNext()` in the Iterator Contract

The **Iterator<E>** interface separates two questions:

- **hasNext()**: Is there a next element to traverse?
- **next()**: What is the next element, and where does traversal state move afterward?

A typical loop looks like:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    process(name);
}
~~~

A loop calls **hasNext()** in the condition on every iteration. Another piece of code might also check beforehand before deciding to invoke a processing function:

~~~java
if (iterator.hasNext()) {
    log("Data remaining");
}

if (iterator.hasNext()) {
    String value = iterator.next();
    process(value);
}
~~~

If the data source has not changed, both checks above must receive the same answer. Calling **next()** must still retrieve the first unvisited element; the earlier check must not silently consume an element.

The principle can be illustrated as follows:

~~~text
Initial state: cursor at element A

hasNext() -> true
hasNext() -> true
hasNext() -> true

next()    -> A
New state: cursor at element B
~~~

The **hasNext()** calls only observe state. It is **next()** that returns the element and advances traversal state.

## 2. Stability of `hasNext()` Does Not Mean Every Source Is Always Immutable

It is necessary to specify the conditions when stating that multiple **hasNext()** calls return the same result: the data source has not changed and the iterator has not been advanced by another operation.

With an unmodified list, if the iterator still has elements, calling **hasNext()** multiple times consecutively continues to return **true**. Once exhausted, subsequent checks continue to return **false**.

~~~java
List<String> values = List.of("A", "B");
Iterator<String> iterator = values.iterator();

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true

System.out.println(iterator.next());    // A
System.out.println(iterator.hasNext()); // true
~~~

This stability does not claim that the result of **hasNext()** is immutable under all circumstances. If the collection changes, a fail-fast iterator may throw **ConcurrentModificationException**; an iterator of a concurrent collection may observe the source under a snapshot or weakly consistent contract.

Therefore, use this practical rule:

- When the source is stable and no **next()**, **remove()**, or mutating operation alters iterator state, repeated **hasNext()** calls must not advance the traversal.
- When the source changes, the result depends on the contract of the iterator and collection.
- Do not use repeated **hasNext()** calls as a locking or data synchronization mechanism.

## 3. Implementing `hasNext()` for an Array-Based Iterator

For an array-backed collection, an iterator usually holds a **cursor** variable representing the index of the next element. If the collection has logical size **size**, the remaining-element condition is **cursor < size**.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class ArrayIterator<E> implements Iterator<E> {
    private final E[] elements;
    private final int size;
    private int cursor;

    ArrayIterator(E[] elements, int size) {
        this.elements = elements;
        this.size = size;

        if (size < 0 || size > elements.length) {
            throw new IllegalArgumentException("Invalid size");
        }
    }

    @Override
    public boolean hasNext() {
        return cursor < size;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        return elements[cursor++];
    }
}
~~~

**hasNext()** only compares `cursor` against `size`. The method neither increments `cursor`, reads and discards an element, nor modifies data in the array.

Example:

~~~java
String[] source = {"A", "B", "C"};
Iterator<String> iterator = new ArrayIterator<>(source, source.length);

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // A
System.out.println(iterator.next());    // B
~~~

Even after checking twice, the iterator still returns `A` first, followed by `B`.

Do not write **return elements[cursor++] != null** inside **hasNext()**. That both increments `cursor` and confuses a **null** value with the end state. If the source allows `null` elements, **hasNext()** must still return `true` when the next element is `null`.

## 4. Implementing `hasNext()` for a Linked List

For a singly linked list, the iterator usually holds a reference to the next node. The remaining-element condition is that the reference is not **null**.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class NodeIterator<E> implements Iterator<E> {
    private Node<E> nextNode;

    NodeIterator(Node<E> head) {
        this.nextNode = head;
    }

    @Override
    public boolean hasNext() {
        return nextNode != null;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        E value = nextNode.item;
        nextNode = nextNode.next;
        return value;
    }

    private static final class Node<E> {
        private final E item;
        private Node<E> next;

        private Node(E item) {
            this.item = item;
        }
    }
}
~~~

Here, **hasNext()** only checks whether a node remains. It does not advance **nextNode** to the following node. Updating the reference happens only in **next()**.

Do not confuse **nextNode == null** with **nextNode.item == null**. An existing node may store a `null` value if the list allows it; in that case, the iterator still has an element to return.

## 5. Common Mistake: Advancing `cursor` Inside `hasNext()`

The following code is incorrect:

~~~java
@Override
public boolean hasNext() {
    return cursor++ < size;
}
~~~

Each call to **hasNext()** increments `cursor`. Even a single check can skip the first element; checking multiple times makes the iterator advance even faster than expected.

Example with three elements and an initial `cursor` of 0:

| Call | `cursor` before call | Result | `cursor` after call |
|---|---:|---|---:|
| `hasNext()` call 1 | 0 | `true` | 1 |
| `hasNext()` call 2 | 1 | `true` | 2 |
| `next()` | 2 | Returns element at index 2 | 3 |

The first two elements were skipped even though **next()** never returned them.

A similar mistake is calling **next()** inside **hasNext()** to "test whether data remains":

~~~java
@Override
public boolean hasNext() {
    try {
        next();
        return true;
    } catch (NoSuchElementException ex) {
        return false;
    }
}
~~~

This approach consumes an element during the check. When the caller actually invokes **next()**, the iterator is already at the next element and may drop data.

**Rule:** `hasNext()` must not alter the observable progress of the iterator. If the algorithm needs to read ahead in the source to determine whether a matching element exists, store that element in an internal buffer.

## 6. Look-Ahead and Filtering Iterators: When Is a Buffer Needed?

A filtering iterator only returns elements matching a condition. To know whether a next matching element exists, it may have to read several elements from the source iterator.

For example, the source contains the values:

~~~text
1, 2, 3, 4, 5, 6
~~~

A filtering iterator returns only even numbers. When **hasNext()** is called the first time, it may have to read `1` and then `2` from the source to find a matching candidate. Without saving `2`, the subsequent **next()** call would miss this element.

The solution is to hold a buffered value along with a flag indicating whether the buffer currently holds an element:

- **nextValue** stores the matching element found.
- **ready** indicates that the buffer has a waiting element, even if its value is `null`.
- **finished** indicates that the source has been checked to the end and no matching element remains.

Example:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<? extends E> source;
    private final Predicate<? super E> predicate;

    private E nextValue;
    private boolean ready;
    private boolean finished;

    FilteringIterator(
            Iterator<? extends E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    private void prepare() {
        if (ready || finished) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextValue = candidate;
                ready = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public E next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        E result = nextValue;
        nextValue = null;
        ready = false;
        return result;
    }
}
~~~

The **prepare()** method may consume the source iterator to find a candidate. However, it only does so when no element is buffered and the source has not been confirmed exhausted. Once **ready = true** is set, subsequent **hasNext()** calls simply return `true` without reading more from the source.

Therefore, distinguish two levels of state:

- The filtering iterator may advance the internal source iterator to locate a matching element.
- To code using the filtering iterator, the buffered element is still the next element and has not been consumed.

The buffer preserves the externally observable contract. Finding an element ahead of time does not mean losing that element.

### Why Is a Separate `ready` Flag Needed?

You cannot use **nextValue != null** to indicate that the buffer holds an element. If the source allows `null` and the predicate accepts `null`, a valid buffered element may itself be `null`.

The **ready** flag represents the presence of an element, while **nextValue** represents the element's value. These two pieces of information must be kept separate.

Example:

~~~java
List<String> values = Arrays.asList("A", null, "B");

Iterator<String> filtered = new FilteringIterator<>(
        values.iterator(),
        value -> value == null || value.equals("B")
);

System.out.println(filtered.hasNext()); // true
System.out.println(filtered.hasNext()); // true
System.out.println(filtered.next());    // null
System.out.println(filtered.next());    // B
System.out.println(filtered.hasNext()); // false
~~~

After two checks, the iterator still holds `null` in the buffer. The first **next()** call returns `null`; the next call returns `B`.

## 7. States and State Transitions

For a simple iterator, traversal state can be viewed through `cursor`:

~~~text
READY(i) --next()--> READY(i + 1)
    |                    |
 hasNext()            hasNext()
    |                    |
    v                    v
   true                 true

READY(size) --hasNext()--> false
READY(size) --next()-----> NoSuchElementException
~~~

For a buffered iterator, the state includes the flags:

| `ready` | `finished` | Meaning | `hasNext()` |
|---:|---:|---|---|
| `false` | `false` | Matching element not yet sought; may need preparation | Call `prepare()`, then return new state |
| `true` | `false` | Element is present in buffer | `true` |
| `false` | `true` | Source exhausted, no remaining results | `false` |
| `true` | `true` | Unused state in this design | Should not occur |

After **next()** retrieves the buffered element, set **ready = false** and clear the buffer reference. Only on the next **hasNext()** call is the next candidate sought.

For a non-filtering source iterator, state can be much simpler. No extra buffer is needed if the data structure allows checking the next element using only a `cursor` or node reference.

## 8. `hasNext()` and `remove()` Eligibility

For an iterator supporting **remove()**, this method removes the element returned by the most recent **next()** call. Calling **hasNext()** does not revoke that removal permission.

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
Iterator<String> iterator = values.iterator();

String value = iterator.next(); // A

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true

iterator.remove(); // Still removes A validly
System.out.println(values); // [B]
~~~

The reason is that **hasNext()** does not alter the last returned element. `remove()` eligibility changes only upon operations defined by the contract, such as calling **next()** or a successful **remove()**.

You must not call **remove()** before **next()**, or call it twice for the same **next()**. Those cases violate the Iterator state and must throw **IllegalStateException** if removal is supported.

## 9. Testing Repeated `hasNext()` Calls with JUnit 5

Tests should observe both the boolean result and the element returned after the checks. Verifying only that **hasNext()** returns `true` is insufficient; you must verify that the cursor did not advance.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class HasNextStabilityTest {

    @Test
    void repeatedTrueDoesNotSkipTheFirstElement() {
        List<String> values = List.of("A", "B");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void repeatedFalseDoesNotChangeExhaustedState() {
        Iterator<String> iterator = List.<String>of().iterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());

        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void hasNextBetweenNextCallsDoesNotSkipElements() {
        Iterator<Integer> iterator = List.of(10, 20, 30).iterator();

        assertEquals(10, iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(20, iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals(30, iterator.next());

        assertFalse(iterator.hasNext());
    }

    @Test
    void hasNextDoesNotInvalidateRemovePermission() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        iterator.remove();

        assertEquals(List.of("B"), values);
    }

    @Test
    void lookAheadIteratorBuffersCandidateAcrossRepeatedChecks() {
        List<Integer> source = List.of(1, 2, 3, 4);
        Iterator<Integer> iterator = new FilteringIterator<>(
                source.iterator(),
                value -> value % 2 == 0
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        assertEquals(2, iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(4, iterator.next());

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
    }

    @Test
    void lookAheadBufferCanHoldNull() {
        List<String> source = Arrays.asList("A", null, "B");
        Iterator<String> iterator = new FilteringIterator<>(
                source.iterator(),
                value -> value == null || value.equals("B")
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
~~~

The tests above confirm:

- Calling **hasNext()** multiple times when data remains does not skip the first element.
- Calling it multiple times when the iterator is exhausted still returns `false`.
- Interleaving **next()** and multiple **hasNext()** calls still traverses in the right order.
- **hasNext()** does not revoke **remove()** permission.
- The filtering iterator keeps the discovered element in the buffer.
- The buffer can hold `null` without confusing it with the unprepared state.

## 10. Common Design and Testing Mistakes

- **Incrementing `cursor` in `hasNext()`:** each check loses an element.
- **Calling `next()` inside `hasNext()`:** checking becomes a data-consuming operation.
- **Using `null` to represent no remaining elements:** cannot distinguish valid `null` from the exhausted state.
- **Not saving the look-ahead element:** a filtering iterator may lose a matching candidate already found.
- **Re-searching for a candidate on every `hasNext()`:** can consume multiple source elements or re-run the predicate unintentionally.
- **Using a buffer without a `ready` flag:** a `null` value makes buffer state indeterminate.
- **Assuming `hasNext()` always returns the same result when the source changes:** this depends on the collection and iterator contract.
- **Treating `hasNext()` as a synchronization operation:** checking multiple times does not lock the data source and does not protect against another thread modifying the collection.

## 11. Checklist Before Finalizing `hasNext()`

1. With a stable source, does calling **hasNext()** multiple times preserve the same result?
2. Does **hasNext()** advance `cursor` or a node reference?
3. Is any **next()** operation called inside **hasNext()**?
4. When the source permits `null`, is a `null` element treated as a valid element?
5. Does a look-ahead buffered iterator separate the element value from the status flag?
6. After **next()** retrieves the buffered element, is the buffer state properly reset?
7. Does calling **hasNext()** preserve **remove()** permission?
8. When exhausted, does **hasNext()** consistently return `false` on an unmodified source?
9. Does **next()** after exhaustion throw **NoSuchElementException**?
10. Do tests cover repeated calls, interleaved calls, empty sources, and `null` elements?

## Self-Assessment

1. Why must **hasNext()** not increment `cursor`?
2. If **hasNext()** is called three times before **next()**, which element must be returned?
3. Why should **next()** not be called inside **hasNext()**?
4. When a filtering iterator must read ahead from the source, what does the buffer guarantee?
5. Why should the **ready** flag be separated from the **nextValue** value?
6. Does calling **hasNext()** after **next()** revoke **remove()** permission?
7. Are the results of multiple **hasNext()** calls always identical when the collection is modified?
8. When an iterator is exhausted, what must **next()** do?

**Suggested answers:** `hasNext()` only checks whether a next element can be retrieved; it does not advance state. Three checks before `next()` must still result in `next()` returning the first unvisited element. Calling `next()` inside `hasNext()` consumes an element and causes the caller to skip data. A filtering iterator uses a buffer to hold the matching candidate until `next()` returns it. The `ready` flag distinguishes "an element is waiting" from the element's value, including `null`. `hasNext()` does not revoke `remove()` permission because it does not change the most recently returned element. When the source changes, behavior depends on the collection contract; do not assume the result is always immutable. When exhausted, `next()` throws `NoSuchElementException`.
