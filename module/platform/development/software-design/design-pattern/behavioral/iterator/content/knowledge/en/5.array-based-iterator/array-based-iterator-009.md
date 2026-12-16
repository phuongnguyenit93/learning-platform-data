# Testing Empty Collections, Single Elements, null, and Duplicates

When implementing an Iterator for an array-backed collection yourself, small cases often reveal cursor bugs most clearly. An empty collection checks the start and end boundaries; a single-element collection checks the transition from having data to exhaustion; a `null` element verifies that the iterator does not use `null` as an end marker; duplicate elements verify that the iterator traverses by position rather than deduplicating repeated values.

This lesson builds an `ArraySequence<E>` with a dynamic array and a one-way iterator. The collection preserves insertion order and allows `null` as well as duplicate values. The iterator has its own cursor, checks exhaustion against the collection size, and supports removing the element just returned. After implementing it, we run JUnit 5 tests for edge cases and key state rules.

## 1. Defining the Contract Before Writing Code

Before implementing, decide what behavior the collection will have. For `ArraySequence<E>` in this lesson, the contract is:

| Characteristic | Chosen Behavior |
| --- | --- |
| Order | Preserves element insertion order |
| `null` values | Allowed to store and return `null` |
| Duplicate elements | Allowed; each insertion creates a separate position |
| Empty collection | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| New iterator | Starts from the beginning and has an independent cursor |
| Removal via iterator | Supports `remove()` for the element just returned by `next()` |
| External structural modification | Active iterators detect it and throw `ConcurrentModificationException` on the next check operation |
| In-place element replacement | Does not modify structure; iterators can still continue |

An important point is that `null` does not mean "no more elements". The iterator uses `cursor < size` to determine whether data remains. Therefore, `next()` can validly return `null` when the current position holds `null`.

Similarly, the iterator does not use element values to determine uniqueness. If the collection contains `"An"`, `"Binh"`, `"An"`, the iterator must return all three positions in order.

## 2. Implementing a Dynamic-Array Collection

Java does not allow directly creating an array of a generic type parameter such as `new E[capacity]`. The standard approach is using `Object[]` to store data and casting at the read site. The collection must manage `size` separately—meaning the current number of elements—because the array's length is its capacity, which may be larger than the actual element count.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements = new Object[4];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    @SuppressWarnings("unchecked")
    public E get(int index) {
        checkElementIndex(index);
        return (E) elements[index];
    }

    public E set(int index, E element) {
        checkElementIndex(index);
        @SuppressWarnings("unchecked")
        E previous = (E) elements[index];
        elements[index] = element;
        return previous;
    }

    @SuppressWarnings("unchecked")
    public E removeAt(int index) {
        checkElementIndex(index);
        E removed = (E) elements[index];
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null;
        modCount++;
        return removed;
    }

    private void ensureCapacity(int minimumCapacity) {
        if (minimumCapacity <= elements.length) {
            return;
        }
        int newCapacity = Math.max(minimumCapacity, elements.length * 2);
        elements = java.util.Arrays.copyOf(elements, newCapacity);
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index + ", size: " + size);
        }
    }

    @Override
    public Iterator<E> iterator() {
        return new ArraySequenceIterator();
    }

    private final class ArraySequenceIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < size;
        }

        @Override
        public E next() {
            checkForComodification();
            if (cursor >= size) {
                throw new NoSuchElementException();
            }
            lastReturned = cursor;
            return ArraySequence.this.get(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned < 0) {
                throw new IllegalStateException("No valid element to remove yet");
            }
            ArraySequence.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
```

The fields and methods have distinct roles:

- `elements` is the array storing element references. The unused portion may contain `null`, so array values cannot be used to infer the element count.
- `size` is the number of valid elements at positions `0` through `size - 1`.
- `modCount` increments when the structure changes—here, when adding or removing an element.
- `cursor` inside the iterator is the position to be returned by the next call to `next()`.
- `lastReturned` records the most recently returned position so `remove()` deletes the right element.
- `expectedModCount` is the structural version expected by the iterator.

`set()` only replaces a value at an existing position, so it does not increment `modCount`. `add()` and `removeAt()` change the size, so they increment `modCount`. When the iterator removes an element itself via `remove()`, it updates `expectedModCount` after the collection mutates so it can continue traversing validly.

## 3. Testing an Empty Collection

For an empty collection, `size == 0`, so `cursor < size` is `false`. `hasNext()` must return `false` right from the start. If a client calls `next()` when no elements remain, the iterator must throw `NoSuchElementException`.

```java
ArraySequence<String> empty = new ArraySequence<>();
Iterator<String> iterator = empty.iterator();

System.out.println(iterator.hasNext()); // false
iterator.next(); // NoSuchElementException
```

You must not return `null` when elements are exhausted. Since the collection allows `null`, doing so would prevent clients from distinguishing two situations: the current element is genuinely `null`, or the iterator has run out of data.

## 4. Testing a Single-Element Collection

With one element, the iterator starts at `cursor = 0`, `size = 1`:

1. Before reading, `hasNext()` returns `true` because `0 < 1`.
2. `next()` returns the element at position `0` and increments cursor to `1`.
3. After reading, `hasNext()` returns `false` because `1 < 1` is false.
4. A subsequent call to `next()` throws `NoSuchElementException`.

```java
ArraySequence<String> one = new ArraySequence<>();
one.add("An");

Iterator<String> iterator = one.iterator();
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // An
System.out.println(iterator.hasNext()); // false
```

This case tests the end boundary of the iterator. A common bug is using `cursor <= size`, causing the iterator to access past the last element. The correct condition is `cursor < size`.

## 5. Testing `null` Elements

The collection in this lesson allows `null`. The iterator must return `null` like a normal element and still increment cursor after reading:

```java
ArraySequence<String> values = new ArraySequence<>();
values.add(null);

Iterator<String> iterator = values.iterator();
System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // null
System.out.println(iterator.hasNext()); // false
```

The termination condition must depend on position and `size`, not on element values. The following implementation is wrong if the collection allows `null`:

```java
// Wrong: null can be a valid element.
E next = elements[cursor++];
if (next == null) {
    return null; // Cannot distinguish valid null from exhaustion.
}
```

A correct approach is checking bounds before reading:

```java
if (cursor >= size) {
    throw new NoSuchElementException();
}
return (E) elements[cursor++];
```

If a collection does not allow `null`, it should validate and reject `null` immediately in `add()` using `Objects.requireNonNull`. Even then, the iterator must still use cursor and size to check exhaustion; element values should not be turned into an implicit termination protocol.

## 6. Testing Duplicate Elements

An iterator traverses each position in the collection. It is not a deduplicating structure. If the same value is added twice, both positions must appear in the traversal pass.

```java
ArraySequence<String> values = new ArraySequence<>();
values.add("An");
values.add("Binh");
values.add("An");

for (String value : values) {
    System.out.println(value);
}
// An
// Binh
// An
```

Do not use an intermediate `Set` to build an iterator for a sequence if the contract requires preserving duplicates and order. Doing so alters the collection's semantics. If a duplicate-free collection is needed, that is a separate abstraction with its own insertion rules.

## 7. Cursor State and Error-Prone Cases

The iterator must maintain the invariant: `cursor` always lies in the range from `0` to `size` during a valid traversal pass. `lastReturned` is `-1` when no element has been returned yet or the most recently returned element has been removed; otherwise, it is the index of the element most recently returned by `next()`.

| Operation | Condition | State Transition |
| --- | --- | --- |
| `hasNext()` | Collection not modified outside the iterator | Does not change cursor; returns `cursor < size` |
| `next()` | Elements remain | Records `lastReturned = cursor`, then increments cursor |
| `next()` when exhausted | `cursor >= size` | Throws `NoSuchElementException` |
| `remove()` before `next()` | `lastReturned == -1` | Throws `IllegalStateException` |
| Valid `remove()` | Valid `lastReturned` exists | Deletes that position, moves cursor back to the removed position, updates version |
| Two consecutive `remove()` calls | Most recent element already removed | Throws `IllegalStateException` |
| Add/remove via collection | `modCount` increments | Old iterator throws `ConcurrentModificationException` on next check |

`hasNext()` must not increment cursor. Clients may call `hasNext()` repeatedly without losing the next element. This is essential for `while (iterator.hasNext())` loops to behave reliably.

## 8. JUnit 5 Tests for the Four Required Cases

The following tests focus on empty collections, single elements, `null`, and duplicate values. They also check the end boundary and verify that repeated calls to `hasNext()` do not alter state.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ArraySequenceBasicTest {
    @Test
    void emptyCollectionHasNoNextElement() {
        ArraySequence<String> values = new ArraySequence<>();
        Iterator<String> iterator = values.iterator();

        assertTrue(values.isEmpty());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void oneElementIsReturnedExactlyOnce() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullIsReturnedAsAValidElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add(null);
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void duplicateValuesAreReturnedAtTheirOwnPositions() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        values.add("Binh");
        values.add("An");
        Iterator<String> iterator = values.iterator();

        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void repeatedHasNextDoesNotConsumeTheNextElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
    }
}
```

The first four tests correspond directly to the cases in the lesson prompt. The fifth test confirms that `hasNext()` only observes state without consuming elements. When running JUnit, all tests must complete with no failed assertions.

## 9. Testing Independent Iterators, Removal, and Collection Modification

Beyond the basic cases, verify that each call to `iterator()` creates a separate cursor, `remove()` adjusts cursor properly, and external structural modifications invalidate older iterators.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class ArraySequenceStateTest {
    @Test
    void iteratorsHaveIndependentCursors() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        values.add("Binh");
        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("An", first.next());
        assertEquals("Binh", first.next());
        assertEquals("An", second.next());
    }

    @Test
    void iteratorRemoveDoesNotSkipFollowingElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        values.add("Binh");
        values.add("Chi");
        Iterator<String> iterator = values.iterator();

        assertEquals("An", iterator.next());
        iterator.remove();

        assertEquals("Binh", iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void externalStructuralChangeInvalidatesIterator() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("An");
        Iterator<String> iterator = values.iterator();
        values.add("Binh");

        assertThrows(ConcurrentModificationException.class,
            iterator::hasNext);
    }
}
```

These tests verify independent cursor state between two iterators, that removing the current element does not skip the next element, and that the fail-fast mechanism detects structural changes outside the iterator.

## 10. Complexity and Common Mistakes

With a dynamic array, key operations have the following costs:

| Operation | Typical Complexity | Explanation |
| --- | --- | --- |
| `hasNext()` | `O(1)` | Compares cursor with size |
| `next()` | `O(1)` | Reads one position and increments cursor |
| `add()` | Amortized `O(1)` | Usually writes at the end; occasionally must allocate and copy the array |
| `get(index)` | `O(1)` | Direct access by index |
| `removeAt(index)` | `O(n)` | May need to shift trailing elements |
| `Iterator.remove()` | `O(n)` | Uses indexed removal and updates cursor |

Common mistakes when implementing:

- Using `cursor <= size` instead of `cursor < size`, causing out-of-bounds access.
- Using `null` to mark the end of data in a collection that allows storing `null`.
- Using a shared cursor in the collection, causing two iterators to interfere with each other's state.
- Forgetting to increment `modCount` when adding or removing elements.
- Incrementing `modCount` when only replacing a value at an existing position even though the contract does not treat that as a structural modification.
- Removing an element without moving cursor back, causing the element shifted into the deleted position to be skipped.
- Letting `hasNext()` increment cursor, causing repeated checks to drop elements.
- Failing to reset `lastReturned` after removal, allowing repeated removal of a single step.

## Conclusion

An iterator for an array-backed collection must clearly manage `size`, `cursor`, the most recently returned position, and the structural version. Relying on `cursor < size`, the iterator handles empty collections and `null` elements properly; traversing by position preserves duplicate values; `next()` throws `NoSuchElementException` when exhausted; `remove()` updates cursor and version according to the contract. Running tests with empty collections, single elements, `null`, duplicate values, and modifications during traversal helps catch boundary bugs early before using the iterator in a real collection.
