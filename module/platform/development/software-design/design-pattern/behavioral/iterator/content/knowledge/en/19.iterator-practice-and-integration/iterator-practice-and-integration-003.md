# Completing a Dynamic Array Iterator with remove() and Modification Detection

A practical iterator must coordinate three parts: the storage structure, traversal state, and rules for when the structure changes. With a dynamic array, elements are stored in an internal array that may need to grow in capacity when elements are added. The iterator must continue reading in the correct order, be able to remove the most recently returned element without skipping the next one, and detect when external code structurally modifies the collection during traversal.

This practice exercise builds a small `IntArrayList` backed by `int[]`, implementing `Iterable<Integer>` and providing an `Iterator<Integer>`. The iterator supports `remove()` and uses a version counter `modCount` to detect structural changes. Through this, we clearly see how the Iterator pattern hides the internal array and index while maintaining the contract between the collection and client code.

## Contract to Maintain

The collection provides basic operations:

- `add(value)` appends an element to the end; if the array is full, capacity grows.
- `get(index)` reads the element at a valid index.
- `set(index, value)` replaces the value at an existing position without changing size.
- `removeAt(index)` removes the element at the index, shifts subsequent elements left, and decrements size.
- `iterator()` returns an iterator independent of other iterators, starting from the first element.

The iterator follows these rules:

1. `hasNext()` indicates whether there are remaining elements to read.
2. `next()` returns the next element and throws `NoSuchElementException` if exhausted.
3. `remove()` removes the most recent element returned by `next()`. There must be a fresh `next()` call before each `remove()`; calling `remove()` before `next()` or calling it twice consecutively throws `IllegalStateException`.
4. Structural changes to the collection outside the iterator invalidate existing iterators. This implementation detects version mismatches and throws `ConcurrentModificationException`.
5. When the iterator itself calls `remove()`, it updates its expected version so it can continue traversing normally.

Structural changes include adding or removing elements because those operations alter size and element positions. Replacing a value at an existing index with `set()` does not alter structure, so it does not increment `modCount`.

## Dynamic Array Implementation

The class below stores data in `int[]`. `size` indicates the number of elements in use; the array length may be larger than `size`. `modCount` increments after each successful add or remove operation.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntArrayList implements Iterable<Integer> {
    private int[] elements;
    private int size;
    private int modCount;

    public IntArrayList() {
        this(4);
    }

    public IntArrayList(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("negative capacity");
        }
        elements = new int[initialCapacity];
    }

    public int size() {
        return size;
    }

    public int get(int index) {
        checkElementIndex(index);
        return elements[index];
    }

    public void set(int index, int value) {
        checkElementIndex(index);
        elements[index] = value;
    }

    public void add(int value) {
        ensureCapacity(size + 1);
        elements[size++] = value;
        modCount++;
    }

    public int removeAt(int index) {
        checkElementIndex(index);

        int removed = elements[index];
        int elementsToMove = size - index - 1;
        if (elementsToMove > 0) {
            System.arraycopy(
                    elements, index + 1,
                    elements, index,
                    elementsToMove);
        }

        elements[--size] = 0;
        modCount++;
        return removed;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity <= elements.length) {
            return;
        }

        int newCapacity = elements.length == 0 ? 1 : elements.length * 2;
        if (newCapacity < minCapacity) {
            newCapacity = minCapacity;
        }
        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Itr();
    }

    private final class Itr implements Iterator<Integer> {
        private int cursor;
        private int lastRet = -1;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < size;
        }

        @Override
        public Integer next() {
            checkForComodification();
            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            lastRet = cursor;
            return elements[cursor++];
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastRet < 0) {
                throw new IllegalStateException();
            }

            IntArrayList.this.removeAt(lastRet);
            cursor = lastRet;
            lastRet = -1;
            expectedModCount = modCount;
        }
    }
}
```

`ensureCapacity()` only replaces the backing array and does not increment `modCount` separately. In `add()`, the logical collection change is recorded once after the element is appended. This ensures one addition corresponds to one structural change, regardless of whether the operation had to allocate a new array.

`removeAt()` shifts subsequent elements left using `System.arraycopy`. For example, `[10, 20, 30, 40]` with index `1` removed becomes `[10, 30, 40]`. The last slot of the active region is cleared to `0` so old values are not retained outside `size`; for a primitive array, this does not relate to reference reclamation, but it keeps the active region's state clean.

## Why Does the Iterator Need Two Positions?

The iterator stores two important state variables:

- `cursor` is the index to be read by the next call to `next()`.
- `lastRet` is the index of the most recent element returned by `next()`, or `-1` if removal is currently not permitted.

Suppose the collection contains `[10, 20, 30, 40]`. After two `next()` calls, the iterator has returned `10` then `20`; at this point `cursor` is `2` and `lastRet` is `1`. When `remove()` is called, the element at index `1` is removed. `30` shifts from index `2` to index `1`, so the iterator must set `cursor = lastRet`. If `cursor = 2` were kept, the next `next()` would return `40` and skip `30`.

After removal, `lastRet` is reset to `-1`. This prevents calling code from removing the same element twice without reading a new element. `expectedModCount` is updated to the new `modCount` because the change was performed by the iterator itself and properly handled.

## Structural Modification Detection Mechanism

When an iterator is created, it captures the current version:

```java
private int expectedModCount = modCount;
```

Each time `add()` or `removeAt()` succeeds, the collection increments `modCount`. Before `hasNext()`, `next()`, or `remove()` executes its work, the iterator compares the two counters. If they differ, a structural operation occurred outside the iterator and the iterator throws `ConcurrentModificationException`.

For example, an iterator is created when the list is `[1, 2]`. If code calls `list.add(3)` and continues using the old iterator, `expectedModCount` still holds the previous version while `modCount` has incremented. The next call to the iterator will detect the discrepancy. Calling code should obtain a new iterator if it wants to traverse the collection after the change.

`set()` does not increment `modCount` because size and element positions do not change. The iterator remains valid and will read the current value at that position when `next()` is called. This is the policy chosen in this practice exercise; if a collection has a different contract, that policy must be clearly documented and tested.

Fail-fast is a bug-detection mechanism, not a synchronization mechanism. The `modCount` counter here is not protected by a lock and does not make `IntArrayList` safe when multiple threads modify it concurrently. In multi-threaded programs, access must be synchronized or a data structure with an appropriate concurrency contract must be chosen. Even in standard collections, fail-fast is only best-effort; `ConcurrentModificationException` should not be used for normal control flow.

## Using the Iterator and Removing During Traversal

The following example removes even numbers. Client code only calls iterator methods and does not need to know the collection stores elements in `int[]`:

```java
IntArrayList numbers = new IntArrayList();
numbers.add(10);
numbers.add(15);
numbers.add(20);
numbers.add(25);
numbers.add(30);

Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    int value = iterator.next();
    if (value % 2 == 0) {
        iterator.remove();
    }
}

// numbers now contains [15, 25]
```

When the iterator removes `10`, element `15` shifts into the first position and `cursor` moves back to that position. The next `next()` returns `15`. Similarly, after removing `20`, the iterator still reads `25`, then removes `30` at the end. There is no need to manually decrement an index inside the loop.

Because the API implements `Iterable<Integer>` and `Iterator<Integer>`, `next()` returns `Integer`. When assigned to an `int` variable, Java unboxes the value; when returning from `int[]` via `Integer`, Java performs boxing. This is convenient for compatibility with generic APIs. If a numeric processing path needs to avoid boxing, a specialized API returning `PrimitiveIterator.OfInt` with `nextInt()` can be designed. Choose the iterator type based on the contract callers need.

## Testing Traversal Behavior and remove()

The tests below use JUnit 5. They verify both the history of read elements and the final state of the collection, making it possible to catch bugs that skip elements after removal.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class IntArrayListTest {
    @Test
    void iteratesInInsertionOrder() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        values.add(30);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(Integer.valueOf(10), iterator.next());
        assertEquals(Integer.valueOf(20), iterator.next());
        assertEquals(Integer.valueOf(30), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeMiddleElementDoesNotSkipFollowingElement() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        values.add(30);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(Integer.valueOf(10), iterator.next());
        assertEquals(Integer.valueOf(20), iterator.next());

        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Integer.valueOf(30), iterator.next());
        assertEquals(2, values.size());
        assertEquals(10, values.get(0));
        assertEquals(30, values.get(1));
    }

    @Test
    void removeFirstElementKeepsNewFirstElementVisible() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(Integer.valueOf(10), iterator.next());
        iterator.remove();

        assertEquals(Integer.valueOf(20), iterator.next());
        assertEquals(1, values.size());
        assertEquals(20, values.get(0));
    }

    @Test
    void removeLastElementLeavesIteratorExhausted() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(Integer.valueOf(10), iterator.next());
        assertEquals(Integer.valueOf(20), iterator.next());
        iterator.remove();

        assertFalse(iterator.hasNext());
        assertEquals(1, values.size());
        assertEquals(10, values.get(0));
    }

    @Test
    void removeBeforeNextIsIllegal() {
        IntArrayList values = new IntArrayList();
        values.add(10);

        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalAddInvalidatesExistingIterator() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        Iterator<Integer> iterator = values.iterator();

        values.add(20);

        assertThrows(ConcurrentModificationException.class,
                () -> iterator.hasNext());
    }

    @Test
    void externalRemoveInvalidatesExistingIterator() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        Iterator<Integer> iterator = values.iterator();

        values.removeAt(0);

        assertThrows(ConcurrentModificationException.class,
                () -> iterator.next());
    }

    @Test
    void replacingValueDoesNotInvalidateIterator() {
        IntArrayList values = new IntArrayList();
        values.add(10);
        values.add(20);
        Iterator<Integer> iterator = values.iterator();

        values.set(0, 99);

        assertEquals(Integer.valueOf(99), iterator.next());
    }
}
```

The first, middle, and last removal tests confirm the iterator adjusts `cursor` properly after shifting the array. The middle removal test is especially important: if you forget to set `cursor = lastRet`, the next value will be skipped. The consecutive removal test confirms `lastRet` is reset. The two external modification tests confirm `modCount` is incremented in both `add()` and `removeAt()`. The `set()` test confirms value replacement is not treated as a structural change in this design.

## Common Implementation Mistakes

| Mistake | Consequence | How to Check or Fix |
|---|---|---|
| Not updating `cursor` after `remove()` | Skips the element that shifted into the removed slot | Set `cursor = lastRet` after removal |
| Not resetting `lastRet` | Allows calling `remove()` twice for the same element | Set `lastRet = -1` after removal |
| Not updating `expectedModCount` after `iterator.remove()` | Iterator treats its own valid removal as an external modification | Synchronize expected version after removal |
| Forgetting to increment `modCount` in a structural operation | Existing iterators fail to detect that change | Increment the counter on every successful add/remove |
| Incrementing `modCount` in `set()` | Invalidates iterators even though size and positions did not change | Increment the counter only per policy for structural changes |
| Checking version after reading data | May return an element from an invalidated state | Check before executing the iterator operation |
| Using `modCount` as a synchronization lock | Gives a false sense of thread safety | Synchronize access or use an appropriate concurrent collection |

## Extending the Practice Exercise

Once the basic tests pass, the collection can be extended in the following directions:

1. **Add `clear()`:** if the collection is non-empty, remove all elements and increment `modCount`; if already empty, decide explicitly whether the operation counts as a structural change and write tests according to that contract.
2. **Add a dedicated `ListIterator`:** supporting bidirectional traversal requires additional state and cursor update rules after `previous()`; you cannot simply rename the existing `Iterator`.
3. **Add a primitive iterator:** return `PrimitiveIterator.OfInt` with `nextInt()` to avoid boxing at the element boundary; design a separate primitive source contract if you want an API that avoids `Iterable<Integer>`.
4. **Test capacity growth:** initialize with a small capacity, add enough elements across multiple resizes, and verify a new iterator reads all data in order.
5. **Test multiple iterators:** create two iterators on the same collection; if one iterator removes an element, the remaining iterator must detect the version change on its next operation.

Upon completion, the implementation must ensure the iterator hides `int[]` and `cursor`, removes the exact last returned element, continues reading the next element after array shifting, and detects external structural modifications according to the published fail-fast policy. These criteria turn the dynamic array example into a complete practice exercise on the Iterator contract, traversal state, and edge-case testing.
