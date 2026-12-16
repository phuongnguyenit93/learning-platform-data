# Implementing remove() with Element Shifting and Cursor Adjustment

When a collection stores elements in a contiguous array, deleting an element in the middle typically requires shifting subsequent elements left to fill the gap. If the collection provides an iterator that supports `remove()`, the iterator must also adjust its traversal state so the next element is not skipped.

These two tasks require close coordination: the collection is responsible for modifying the array and size; the iterator identifies the element eligible for removal, invokes the collection's deletion operation, and updates cursor. This lesson builds an array-backed collection in Java, implements `Iterator.remove()`, and analyzes common edge cases.

## 1. Structure of an Array-Backed Collection

A linear array-backed collection typically manages three components:

- `elements`: the array holding the data.
- `size`: the actual number of elements currently stored.
- `capacity`: the array length, i.e., the number of slots it can hold before needing expansion.

In Java, `capacity` is simply `elements.length`. Only positions from `0` to `size - 1` hold valid elements. Slots from `size` onward are spare empty space.

For example, an array has capacity 8 but only 5 elements:

~~~text
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [C]  [D]  [E]  [ ]  [ ]  [ ]
size = 5
capacity = 8
~~~

When removing the element at index 2, element C is deleted. D and E must shift left by one position:

~~~text
Before removal:
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [C]  [D]  [E]  [ ]  [ ]  [ ]

After shifting left:
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [D]  [E]  [ ]  [ ]  [ ]  [ ]
size = 4
capacity = 8
~~~

The array keeps the same length during this operation. Only `size` decreases by one; capacity remains 8. Retaining the empty region lets the collection add elements later without allocating a new array immediately.

## 2. Shifting Elements on Removal

For an element to remove at position `index`, the number of elements that must shift is:

`moved = size - index - 1`

If `index` is the last element, `moved` equals 0 and no copying is needed. If the element is at the beginning of the array, nearly all remaining elements must shift left.

In Java, `System.arraycopy` copies an array region efficiently:

~~~java
int moved = size - index - 1;

if (moved > 0) {
    System.arraycopy(
        elements,
        index + 1,
        elements,
        index,
        moved
    );
}
~~~

The parameters are, in order: source array, starting read position, destination array, starting write position, and number of elements to copy. Source and destination can be the same array; `System.arraycopy` handles overlapping memory regions.

After shifting, the last slot that used to hold a valid element still holds an old reference. For an object array, assign `null` to that slot to release the reference and avoid retaining objects that no longer belong to the collection:

~~~java
elements[--size] = null;
~~~

The order of operations is critical:

1. Shift trailing elements left if any exist.
2. Decrement `size`.
3. Assign `null` to the slot that just became empty.
4. Update the structural modification counter if the collection uses a fail-fast policy.

Example of an internal removal method:

~~~java
private void removeAt(int index) {
    if (index < 0 || index >= size) {
        throw new IndexOutOfBoundsException("index: " + index);
    }

    int moved = size - index - 1;

    if (moved > 0) {
        System.arraycopy(elements, index + 1, elements, index, moved);
    }

    elements[--size] = null;
    modCount++;
}
~~~

This method does not need to shrink capacity. It only changes the active data region. The time complexity of removal is `O(n - index)` because elements after the removed position must shift; removing the last element has a shift cost of `O(1)`.

## 3. Iterator State for an Array

An array iterator needs to know the next position and the position of the element just returned. Commonly used variables are:

| Variable | Meaning |
|---|---|
| `cursor` | Index to be returned on the next call to `next()`. |
| `lastReturned` | Most recent index returned by `next()`; used to determine which element `remove()` is allowed to delete. |
| `expectedModCount` | Structural version recorded by the iterator upon creation or after removing an element itself. |

Suppose the collection contains `[A, B, C, D]`. When the iterator is newly created:

~~~text
elements: [A] [B] [C] [D]
cursor = 0
lastReturned = -1
~~~

After the first `next()`, the iterator returns A and increments cursor:

~~~text
elements: [A] [B] [C] [D]
             ^
cursor = 1
lastReturned = 0
~~~

`cursor` points to the element that will be returned next; `lastReturned` points back to A. Thus, `remove()` can delete A without searching by value.

When `next()` has never been called, `lastReturned` holds a negative value. After a successful removal, reset `lastReturned` back to -1 to prevent removing twice for the same traversal step.

## 4. Why Must cursor Move Back to the Removed Position?

This is the most error-prone part when implementing an iterator for an array.

Suppose the collection contains `[A, B, C, D]`. The iterator has called `next()` twice:

- First call returns A, cursor moves from 0 to 1.
- Second call returns B, cursor moves from 1 to 2.
- `lastReturned` equals 1.

If `remove()` is called to delete B, the collection shifts C and D left:

~~~text
Before removal:
index:       0    1    2    3
elements:   [A]  [B]  [C]  [D]
cursor = 2
lastReturned = 1

After removing B and shifting:
index:       0    1    2    3
elements:   [A]  [C]  [D]  [ ]
size = 3
~~~

If cursor stayed at 2, the next `next()` call would return D. Element C shifted into index 1, yet was skipped.

Therefore, after removing the element at `lastReturned`, you must set:

~~~java
cursor = lastReturned;
lastReturned = -1;
~~~

The next `next()` reads at index 1 and returns C. Cursor then increments to 2 as usual.

This rule applies to every position:

- Removing the first element: cursor returns to 0.
- Removing a middle element: cursor returns to the middle position just removed.
- Removing the last element: cursor returns to the new end index; at that point cursor equals size and `hasNext()` returns false.

## 5. Implementing ArraySequence with an Iterator Supporting remove()

The following example builds a generic collection `ArraySequence<E>`. Data is stored in `Object[]` so it can hold any reference type. The `get()` method casts at a given position; `add()` expands the array when needed; the iterator supports removal by calling the internal deletion method.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements = new Object[8];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public E get(int index) {
        checkElementIndex(index);
        return elementAt(index);
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity <= elements.length) {
            return;
        }

        int newCapacity = Math.max(elements.length * 2, minCapacity);
        Object[] expanded = new Object[newCapacity];
        System.arraycopy(elements, 0, expanded, 0, size);
        elements = expanded;
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    private void removeAt(int index) {
        checkElementIndex(index);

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
            return elementAt(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Must call next() successfully before remove()."
                );
            }

            ArraySequence.this.removeAt(lastReturned);

            // Trailing elements shifted left; read again at the removed position.
            cursor = lastReturned;

            // Each successful next() allows at most one remove().
            lastReturned = -1;

            // Accept the structural modification performed by this iterator.
            expectedModCount = modCount;
        }
    }
}
~~~

Key points to note:

- `iterator()` creates a new iterator, so two traversal passes have independent cursors.
- `next()` checks for exhaustion before reading and throws `NoSuchElementException` if no data remains.
- `remove()` throws `IllegalStateException` if there is no valid element to remove.
- The internal deletion method is responsible for shifting the array, decrementing size, clearing the old reference, and incrementing `modCount`.
- The iterator updates `expectedModCount` after its own removal so the next traversal step remains valid.
- If elements are added to the collection externally, the structural version mismatches and the iterator fails fast.

Here `modCount` increments when adding or removing elements. Those are structural modifications. If the collection adds a method that replaces a value at an index without changing the count or order of elements, incrementing the structural counter is usually unnecessary.

## 6. Tracing a Traversal Pass with Removals

Given an initial array `[10, 20, 30, 40]` and a condition to remove even numbers greater than 10, the iterator steps through each element:

| Step | Operation | Array After Operation | cursor | lastReturned |
|---:|---|---|---:|---:|
| 1 | `next()` returns 10 | [10, 20, 30, 40] | 1 | 0 |
| 2 | `next()` returns 20 | [10, 20, 30, 40] | 2 | 1 |
| 3 | `remove()` deletes 20 | [10, 30, 40] | 1 | -1 |
| 4 | `next()` returns 30 | [10, 30, 40] | 2 | 1 |
| 5 | `remove()` deletes 30 | [10, 40] | 1 | -1 |
| 6 | `next()` returns 40 | [10, 40] | 2 | 1 |
| 7 | `remove()` deletes 40 | [10] | 1 | -1 |
| 8 | `hasNext()` | [10] | 1 | -1 |

Client code:

~~~java
ArraySequence<Integer> values = new ArraySequence<>();
values.add(10);
values.add(20);
values.add(30);
values.add(40);

Iterator<Integer> iterator = values.iterator();

while (iterator.hasNext()) {
    int value = iterator.next();

    if (value % 2 == 0 && value != 10) {
        iterator.remove();
    }
}

for (int i = 0; i < values.size(); i++) {
    System.out.println(values.get(i));
}
// 10
~~~

Removing multiple consecutive elements is an important test case. After each array shift, cursor must return to the deleted position to inspect the element that just shifted into it. Otherwise, the algorithm may skip adjacent elements that match the condition.

## 7. Edge Cases to Handle

| Case | Expected Behavior |
|---|---|
| Empty array | `hasNext()` returns false; `next()` throws `NoSuchElementException`. |
| `next()` not called yet | `remove()` throws `IllegalStateException`. |
| Calling `remove()` twice in a row | Second call throws `IllegalStateException`. |
| Removing the first element | Cursor returns to 0 to read the next element that shifted left. |
| Removing a middle element | Cursor returns to the removed index so no element is skipped. |
| Removing the last element | Size decreases; cursor equals the new size and traversal can finish. |
| Removing multiple consecutive elements | Every element shifting into the removed position is still inspected. |
| External addition to the collection | Iterator fails fast upon detecting a `modCount` mismatch. |
| Two iterators traversing simultaneously | Each iterator has its own cursor; the other iterator may fail fast after one iterator removes an element. |

A common mistake is testing only middle removal while forgetting the first or last element. Verify that `moved = size - index - 1` yields 0 when removing the last element, and that `elements[--size] = null` always clears the right final slot after shifting.

Another mistake is forgetting to reset `lastReturned` to an invalid state after removal. In that case, a client could call `remove()` repeatedly and accidentally delete the following element without having called `next()` to receive it.

## 8. Testing with JUnit 5

Tests should focus on data outcomes and iterator protocol state. The example below assumes `ArraySequence<E>` above resides in the same package as the test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class ArraySequenceTest {
    @Test
    void emptySequenceHasNoNextElement() {
        ArraySequence<Integer> values = new ArraySequence<>();
        Iterator<Integer> iterator = values.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeMiddleAndContinueAtShiftedElement() {
        ArraySequence<String> values = new ArraySequence<>();
        values.add("A");
        values.add("B");
        values.add("C");
        values.add("D");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(3, values.size());
        assertEquals("A", values.get(0));
        assertEquals("C", values.get(1));
        assertEquals("D", values.get(2));
        assertEquals("C", iterator.next());
    }

    @Test
    void removeAdjacentMatchesWithoutSkipping() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(2);
        values.add(4);
        values.add(6);
        values.add(7);

        Iterator<Integer> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        assertEquals(1, values.size());
        assertEquals(7, values.get(0));
    }

    @Test
    void removeBeforeNextIsIllegal() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(1);

        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void cannotRemoveTwiceAfterOneNext() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(1);

        Iterator<Integer> iterator = values.iterator();
        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(1);
        values.add(2);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(1, iterator.next());

        values.add(3);

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void removeLastElementEndsIteration() {
        ArraySequence<Integer> values = new ArraySequence<>();
        values.add(10);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(10, iterator.next());
        iterator.remove();

        assertEquals(0, values.size());
        assertFalse(iterator.hasNext());
    }
}
~~~

These test cases verify:

- An empty collection obeys the `hasNext()` and `next()` contract.
- Middle removal shifts elements properly and cursor continues at the shifted element.
- Removing adjacent elements skips no data.
- The iterator prevents calling `remove()` in an invalid state.
- External structural modifications are detected.
- Removing the last element terminates traversal properly.

When extending the collection, add tests for capacity expansion, `null` elements if allowed by the API, removing from the beginning of the array, and multiple coexisting iterators. Do not rely on `ConcurrentModificationException` to synchronize multiple threads; `modCount` is only a best-effort error-detection mechanism.

## 9. Complexity and Data Structure Choice

With a contiguous array, removal must shift trailing elements. If removing at index `i` in a collection with `n` elements, the number of elements to shift is `n - i - 1`.

| Removal Position | Elements to Shift | Cost |
|---|---:|---|
| Last element | 0 | `O(1)` |
| Middle element | Depends on number of trailing elements | `O(n)` in general |
| First element | `n - 1` | `O(n)` |

The advantages of an array are fast index-based access and contiguous memory layout. The drawback is that deleting at the beginning or middle requires shifting elements. If an application frequently deletes from the front of the list, a structure such as a linked list or deque may be better suited, depending on access requirements and memory overhead.

Even when the underlying data structure differs, the Iterator contract can stay the same. Clients call `next()` to receive an element and `remove()` to request removing the element just received; the collection and iterator coordinate the structural update details.

## 10. Checklist for Finalizing an Array-Based Iterator

Before finalizing an iterator for an array-backed collection, confirm:

1. `size` always represents the number of valid elements, not the array's capacity.
2. Removal shifts the exact slice from `index + 1` to the last active element.
3. The final slot after decrementing size is set to `null` to release the reference.
4. `cursor` returns to `lastReturned` after removal so the newly shifted element is not skipped.
5. `lastReturned` is invalidated after removal and is only reset by a successful `next()`.
6. `expectedModCount` is updated after a modification performed by the iterator itself.
7. Front, middle, end, consecutive removals, and external modifications have been tested.

When removing in an array, shifting elements is only half of the problem. The iterator must also maintain the correct traversal position after the data changes. Proper coordination among `removeAt()`, `cursor`, and `lastReturned` helps the collection preserve element order, avoid skipping data, and adhere to the `Iterator.remove()` contract.
