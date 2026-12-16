# Separating lastReturned from cursor to Track the Last Returned Element

When implementing an Iterator for an array-backed collection yourself, two common operations are retrieving the next element and removing the element just retrieved. These two operations need to know two different positions: the position of the element to be returned next and the position of the most recently returned element.

If a single index variable is used for both purposes, removal can easily confuse the element to remove with the next element. The clear design is to separate:

- **cursor**: the index of the element that the next call to next() will return. It is also the boundary between the traversed part and the untraversed part.
- **lastReturned**: the index of the most recently successfully returned element. This value indicates whether the iterator is currently in a state that permits remove().

These two variables describe two different events in a traversal pass. next() updates both; remove() uses lastReturned to delete the exact element just returned and then adjusts cursor according to how the trailing elements shift.

## Two Indices Holding Two Distinct Meanings

Suppose the array currently holds four elements in the order A, B, C, D. When a new iterator is created, no element has been returned yet:

| Moment | cursor | lastReturned | Meaning |
|---|---:|---:|---|
| Just created iterator | 0 | -1 | next() will return A; no valid element to remove yet |
| After next() returns A | 1 | 0 | next() will return B; A is the element just returned |
| After next() returns B | 2 | 1 | next() will return C; B is the element just returned |
| After next() returns C | 3 | 2 | next() will return D; C is the element just returned |
| After next() returns D | 4 | 3 | No more elements; D is the element just returned |

The initialization convention **lastReturned = -1** means no successful call to next() has occurred since the iterator was created or since the most recent remove(). Because valid array indices start at 0, the value -1 is a convenient marker to recognize that remove() is currently invalid.

**cursor** is not the index of the element just returned. After next() returns B at index 1, cursor has already incremented to 2 to point to C. If remove() is called right now, the element to delete is B at index 1—namely lastReturned—rather than the element at cursor.

## State Transitions When Calling next()

For an array-backed collection, next() should execute in the following order:

1. Check whether the collection was structurally modified outside the iterator if the design applies fail-fast.
2. Check that cursor is still within the range of existing elements. If cursor already equals size, throw NoSuchElementException.
3. Record cursor into lastReturned to remember the position of the element about to be returned.
4. Read the element at cursor, increment cursor by one, and return the value.

For example, before calling next(), cursor equals 1 and lastReturned equals 0. Calling next() returns B, after which cursor equals 2 and lastReturned equals 1. The iterator has accurately recorded B as the element just returned while remaining ready to fetch C on the next call.

Cursor should not be incremented before bounds checking. If the array is empty or exhausted, next() must throw NoSuchElementException per the Iterator contract. Array access must not be allowed to raise ArrayIndexOutOfBoundsException in place of the exception required by the protocol.

## State Transitions When Calling remove()

According to Java's Iterator contract, remove() deletes the element returned by the most recent call to next(). It does not delete the element that next() is about to return. Therefore, remove() uses lastReturned as the deletion index.

After deleting an element in an array, the elements following it shift left by one position. cursor must be adjusted accordingly so the next element is not skipped:

1. Check that the iterator has not suffered external structural modification.
2. If lastReturned equals -1, throw IllegalStateException because there is no valid element to remove or that element has already been removed.
3. Delete the element at lastReturned and shift subsequent elements left.
4. Reset cursor back to lastReturned because the next element has shifted into the deleted position.
5. Set lastReturned to -1 to prevent removing the same element twice.
6. Synchronize the iterator's expected modification count with the collection.

For example, suppose the array is currently [A, B, C, D]. The iterator has called next() twice, so cursor = 2 and lastReturned = 1. Calling remove() deletes B. The array becomes [A, C, D], and size shrinks to 3. Because C has shifted from index 2 to index 1, cursor must return to 1. The next call to next() returns C, without skipping C and without returning A again.

| State | Array | size | cursor | lastReturned |
|---|---|---:|---:|---:|
| Initial | [A, B, C, D] | 4 | 0 | -1 |
| next() returns A | [A, B, C, D] | 4 | 1 | 0 |
| next() returns B | [A, B, C, D] | 4 | 2 | 1 |
| remove() deletes B | [A, C, D] | 3 | 1 | -1 |
| next() returns C | [A, C, D] | 3 | 2 | 1 |

Resetting lastReturned to -1 after remove() is crucial. Without resetting it, a caller could invoke remove() a second time without a fresh next() and accidentally delete another element at the same index. The contract requires that second remove() call to throw IllegalStateException.

## Implementing an Array-Backed Collection

The following example builds a small collection backed by an internal array and implementing Iterable<E>. The goal is to clarify the relationship between cursor, lastReturned, and element shifting when the iterator removes elements.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArrayCollection<E> implements Iterable<E> {
    private Object[] elements = new Object[0];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    public E get(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }

        @SuppressWarnings("unchecked")
        E value = (E) elements[index];
        return value;
    }

    private void ensureCapacity(int required) {
        if (required > elements.length) {
            int newCapacity = Math.max(required, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void removeAt(int index) {
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }

        elements[--size] = null;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new ArrayIterator();
    }

    private final class ArrayIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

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

            @SuppressWarnings("unchecked")
            E value = (E) elements[cursor];
            cursor++;
            return value;
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Can only remove after a successful next()"
                );
            }

            ArrayCollection.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
            expectedModCount = modCount;
        }

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }
    }
}
~~~

In this class, cursor and lastReturned both belong to each individual iterator, not shared collection state. As a result, two iterators created on the same collection can traverse independently. The collection holds size, the array, and modCount; each iterator holds its traversal position and the modification count it expects.

The removeAt() method shifts trailing elements left using System.arraycopy(). Afterward, it sets the last slot that just became spare to null so no unnecessary reference is retained and decrements size. Each structural modification increments modCount.

The iterator calls removeAt(lastReturned), then sets cursor back to the removed position. It also updates expectedModCount because the iterator itself just performed a valid modification. Consequently, subsequent calls to hasNext() or next() after remove() are not mistakenly treated as external modifications.

This example allows null elements in the array. next() still returns null if null is the element at cursor; exhaustion is determined by cursor and size, not by element values. When cursor reaches size, next() throws NoSuchElementException.

## Why Is remove() State Checking Needed?

Iterator.remove() is an optional operation, but if implemented, it must obey state rules:

| Operation Sequence | Result |
|---|---|
| remove() immediately after creating iterator | IllegalStateException |
| next(); remove() | Removes the element just returned |
| next(); remove(); remove() | Second remove() throws IllegalStateException |
| next(); next(); remove() | Removes the element returned by the second next() |
| next(); next(); remove(); next() | Can continue from the element immediately following the removed one |
| next(); modify collection externally via add(); next() | ConcurrentModificationException per the example's fail-fast policy |

lastReturned is updated only when next() returns successfully. If next() throws NoSuchElementException, lastReturned must not be set to a bogus index. If remove() succeeds, lastReturned must be reset to -1.

Separating the two variables makes checking these conditions straightforward. cursor represents the next position, whereas lastReturned represents the current permission to remove. Merging them into one would force code to infer the last returned element from an already-incremented position, which is error-prone when array shifting occurs.

## Testing the Iterator States

Tests should focus on public behavior: returned elements, removed elements, order after removal, and exceptions when operations are invoked at invalid times. With JUnit 5, you can verify as follows:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ArrayCollectionTest {
    @Test
    void removeXoaPhanTuVuaDuocTraVeVaKhongBoQuaPhanTuSau() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("A");
        values.add("B");
        values.add("C");

        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());

        iterator.remove();

        assertEquals(2, values.size());
        assertEquals("A", values.get(0));
        assertEquals("C", values.get(1));
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeTruocNextNemIllegalStateException() {
        ArrayCollection<Integer> values = new ArrayCollection<>();
        values.add(10);

        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(10, iterator.next());
    }

    @Test
    void khongTheXoaHaiLanChoCungMotLanNext() {
        ArrayCollection<Integer> values = new ArrayCollection<>();
        values.add(10);
        values.add(20);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(10, iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(20, iterator.next());
    }

    @Test
    void nextSauPhanTuCuoiNemNoSuchElementException() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("only");

        Iterator<String> iterator = values.iterator();
        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorPhatHienThayDoiCauTrucTuBenNgoai() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();
        values.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void removeThongQuaIteratorCapNhatBoDemDuKien() {
        ArrayCollection<String> values = new ArrayCollection<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
    }
}
~~~

The first test is the most important for this topic: after next() has returned A and B, remove() must delete B. The array retains A and C; cursor is adjusted so the next next() returns C. If cursor were not decremented after shifting, the iterator would skip C or report exhaustion prematurely.

The remaining tests confirm that remove() state is valid only once per successful next(), next() reports exhaustion with NoSuchElementException, and structural modifications outside the iterator are detected per the example's fail-fast policy. The iterator remove() test also confirms that expectedModCount is synchronized after a modification performed by the iterator itself.

## Limitations and Costs of This Approach

With an array, fetching the next element costs O(1) because the iterator simply reads at cursor and increments the index. Removing an element in the middle costs O(n) in the worst case because subsequent elements must shift left. Removing the last element requires shifting no elements.

This design is suitable when a collection needs sequential traversal and support for removing the most recently returned element. If an application frequently deletes elements in the middle, a linked structure may be more appropriate, though index-based access will have a different cost. Callers can still work with Iterable or Iterator if the traversal contract stays unchanged.

modCount and expectedModCount in the example serve as a fail-fast mechanism to detect certain structural modifications outside the iterator. This is a best-effort usage-error detection measure, not a lock, and does not make the collection safe when multiple threads modify it concurrently. If concurrent access is required, you must design a synchronization mechanism or choose a data structure with an appropriate concurrency policy.

## Principles to Remember

- cursor points to the element that next() will return next.
- lastReturned stores the index of the element most recently returned successfully by next().
- next() assigns lastReturned before incrementing cursor.
- remove() deletes at lastReturned, not at cursor.
- After shifting the array, set cursor back to lastReturned so the next element is not skipped.
- After remove(), set lastReturned to -1 so the same next() cannot remove twice.
- When the iterator validly mutates the collection itself, update expectedModCount; external structural modifications must be handled according to the published policy.

Separating cursor and lastReturned makes iterator state easy to read and test. Each variable has a single responsibility: one controls the next element, and the other remembers the element just returned to execute remove() in compliance with the contract.
