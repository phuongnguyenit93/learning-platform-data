# Representing Logical Size and Backing Array Capacity

When implementing an array-backed collection yourself, you need to distinguish between **the number of elements that actually belong to the collection** and **the number of slots the array can hold**. The actual number of elements is called the logical size (`size`); the number of slots in the backing array is the capacity (`capacity`). These two values often differ because the collection may retain empty slots for adding elements later without allocating a new array after every insertion.

The iterator must traverse according to the logical size. The backing array may still have many empty slots after the last element; if the iterator uses the array's length as its bound, it will read slots that do not belong to the collection. Understanding and maintaining the boundary between `size` and `capacity` is foundational to implementing a dynamic-array collection correctly.

After this lesson, you will be able to:

- Distinguish logical size from backing array capacity.
- Maintain the invariant `0 <= size <= capacity` across add, remove, and clear operations.
- Expand the array when needed while preserving existing elements.
- Write an iterator that only traverses positions within the logical range `[0, size)`.
- Test empty arrays, arrays with spare slots, `null` elements, and capacity changes.

## 1. Two Numbers Describing Two Different Things

Suppose a list has a backing array of six slots but currently holds only three elements:

```text
Index:          0       1       2       3       4       5
Backing array: [ An ] [ Bình ] [ Chi ] [ empty] [ empty] [ empty]
               <---- part of collection ---->

size = 3
capacity = 6
```

`size` equals the number of elements currently in the collection. `capacity` equals the maximum number of elements that can be stored in the current array before resizing is needed. In the example, only indices from `0` to `size - 1` belong to the collection. Slots from `size` to `capacity - 1` are the spare region.

With a backing array `elements`, the logical size is typically stored in a separate field:

```java
private Object[] elements;
private int size;

public int size() {
    return size;
}

public int capacity() {
    return elements.length;
}
```

A Java array has a fixed `length` field once created. Therefore, adding an element beyond capacity requires creating another array and copying the data. The `size` field indicates how many leading slots currently hold valid elements of the collection, whereas `elements.length` indicates the total number of usable slots.

The core invariant is:

\[
0 \leq \text{size} \leq \text{elements.length}
\]

When `size == 0`, the collection is empty, even though the backing array may have a capacity greater than zero. When `size == elements.length`, the array is full and the next insertion requires expanding the capacity. When `0 < size < elements.length`, part of the array is still free.

## 2. Why the Iterator Must Use `size`, Not `capacity`

An iterator represents the elements belonging to the collection, not every physical slot of the array. For the example with three elements and a capacity of six, a traversal pass must return exactly `An`, `Bình`, `Chi` and then stop.

The correct condition for an index-based iterator is:

```java
public boolean hasNext() {
    return cursor < size;
}
```

The incorrect condition is:

```java
public boolean hasNext() {
    return cursor < elements.length; // Wrong: steps into the spare region
}
```

If `elements.length` is used, the iterator may return `null` from slots that were never added to the collection. This bug is easily masked when examples only use non-`null` elements, but it surfaces immediately when capacity exceeds logical size.

A `null` value cannot be used to detect the last element. A general-purpose collection may allow `null` as a valid element. For instance, a list might contain `["An", null, "Chi"]`; `size` is still three and the iterator must return all three elements. The traversal boundary must be based on the number of added elements, not on the contents of each slot.

A basic traversal pass uses `cursor` starting at 0:

```text
size = 3, capacity = 6

cursor = 0  -> hasNext() true  -> next() returns elements[0]
cursor = 1  -> hasNext() true  -> next() returns elements[1]
cursor = 2  -> hasNext() true  -> next() returns elements[2]
cursor = 3  -> hasNext() false
```

When `cursor == size`, the iterator has passed all valid elements, even though `cursor` is still less than `capacity`.

## 3. Maintaining Size and Capacity When Adding Elements

An `add()` operation needs to ensure there are enough slots before writing an element. If the array is full, the collection creates a larger array, copies the existing elements, and then adds the new element at index `size`.

```java
private void ensureCapacity(int requiredCapacity) {
    if (requiredCapacity <= elements.length) {
        return;
    }

    int oldCapacity = elements.length;
    long candidateCapacity = oldCapacity == 0
        ? 1L
        : oldCapacity + (oldCapacity >> 1) + 1L;
    long newCapacity = Math.max(requiredCapacity, candidateCapacity);
    if (newCapacity > Integer.MAX_VALUE) {
        newCapacity = requiredCapacity;
    }

    elements = Arrays.copyOf(elements, (int) newCapacity);
}

public void add(E element) {
    ensureCapacity(size + 1);
    elements[size] = element;
    size++;
}
```

The example uses a growth factor of roughly 1.5x to reduce the number of reallocations when adding many elements. This is an implementation policy, not a requirement of `Iterator` or `Iterable`. A collection can choose a different growth factor depending on memory requirements and copying costs.

The update order is critical:

1. Ensure the array has at least `size + 1` slots.
2. Write the element into `elements[size]`.
3. Increment `size` to bring the newly written slot into the logical range.

If `size` is incremented before ensuring capacity, the collection could expose an element that has no storage slot yet. If an iterator runs while `size` has been incremented but the element has not yet been written, it could observe an incomplete state. For multithreaded access, these operations also require proper synchronization; single-statement ordering alone does not make a collection thread-safe.

## 4. Removing Elements and Handling Empty Slots

When removing an element from the middle of an array list, subsequent elements are usually shifted left to preserve order. Then `size` is decremented and the reference in the last slot—which has just become part of the spare region—is cleared.

```java
public E removeAt(int index) {
    checkIndex(index);
    E removed = elementAt(index);

    int elementsToMove = size - index - 1;
    if (elementsToMove > 0) {
        System.arraycopy(
            elements, index + 1, elements, index, elementsToMove
        );
    }

    elements[--size] = null;
    return removed;
}
```

Example of removing the element at index 1:

```text
Before: [ An ] [ Bình ] [ Chi ] [ empty] [ empty]
size = 3, capacity = 5

After:  [ An ] [ Chi  ] [ null ] [ empty] [ empty]
size = 2, capacity = 5
```

Capacity remains five because the array has not been shrunk. Only the logical size decreases from three to two. Assigning `null` to the last slot clears the old reference so the removed object is not unnecessarily retained in the array.

When clearing all elements, you can clear references within the logical range and then set `size` to zero:

```java
public void clear() {
    Arrays.fill(elements, 0, size, null);
    size = 0;
}
```

After `clear()`, the list is empty but still retains its existing capacity so those slots can be reused when new elements are added. If you want to reclaim the spare memory, the collection can provide a separate operation such as `trimToSize()` to create an array whose length equals `size`. This is a memory management decision of the collection, not the iterator's responsibility.

## 5. Implementing a Complete Array Collection and Iterator

The following example combines the ideas above into a self-contained compilable class. The collection owns `elements`, `size`, and capacity management. The iterator owns `cursor` and checks the structural version to detect external modifications during traversal.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DanhSachMang<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public DanhSachMang() {
        this(4);
    }

    public DanhSachMang(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity must not be negative");
        }
        elements = new Object[initialCapacity];
    }

    public int size() {
        return size;
    }

    public int capacity() {
        return elements.length;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size] = element;
        size++;
        modCount++;
    }

    public E get(int index) {
        checkIndex(index);
        return elementAt(index);
    }

    public E removeAt(int index) {
        checkIndex(index);
        E removed = elementAt(index);

        int elementsToMove = size - index - 1;
        if (elementsToMove > 0) {
            System.arraycopy(
                elements, index + 1, elements, index, elementsToMove
            );
        }

        elements[--size] = null;
        modCount++;
        return removed;
    }

    public void clear() {
        Arrays.fill(elements, 0, size, null);
        size = 0;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private void ensureCapacity(int requiredCapacity) {
        if (requiredCapacity <= elements.length) {
            return;
        }

        int oldCapacity = elements.length;
        long candidateCapacity = oldCapacity == 0
            ? 1L
            : oldCapacity + (oldCapacity >> 1) + 1L;
        long newCapacity = Math.max(requiredCapacity, candidateCapacity);
        if (newCapacity > Integer.MAX_VALUE) {
            newCapacity = requiredCapacity;
        }

        elements = Arrays.copyOf(elements, (int) newCapacity);
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("Index: " + index);
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    private final class Itr implements Iterator<E> {
        private int cursor;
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
            return elementAt(cursor++);
        }

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }
    }
}
```

This class does not implement `Iterator.remove()`, so removing through the iterator keeps the default unsupported behavior. Calling code can remove elements via `removeAt()` when no traversal is active. If you want to support removal during traversal, the iterator must remember the index of the most recently returned element, invoke the collection's removal operation, adjust `cursor` after elements shift, and update `expectedModCount`.

## 6. How to Read and Interpret a List's State

Suppose a list has `capacity = 8` and `size = 5`:

| Index | Content | Belongs to collection? |
| ---: | --- | --- |
| 0 | Element A | Yes |
| 1 | Element B | Yes |
| 2 | `null` (if validly added) | Yes |
| 3 | Element D | Yes |
| 4 | Element E | Yes |
| 5 | Spare slot | No |
| 6 | Spare slot | No |
| 7 | Spare slot | No |

Several important conclusions:

- `size()` returns 5, not 8.
- `capacity()` returns 8.
- `get(5)` must throw `IndexOutOfBoundsException`, even though index 5 is within the physical bounds of the array.
- The iterator returns exactly five elements, where the element at index 2 may be `null`.
- Adding a sixth element can use the spare slot without allocating a new array.

This is why every public API accessing by position must validate against `size`, not against `elements.length`. Capacity is an implementation detail for memory management; logical size is what describes the contents the collection commits to providing.

## 7. Testing the Boundary Between `size` and `capacity`

Tests should verify that the iterator stops at the logical size even when the array still has empty slots. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DanhSachMangTest {
    @Test
    void iteratorChiDuyetDenSizeKhongDuyetHetCapacity() {
        DanhSachMang<String> danhSach = new DanhSachMang<>(8);
        danhSach.add("An");
        danhSach.add("Binh");

        assertEquals(2, danhSach.size());
        assertEquals(8, danhSach.capacity());

        Iterator<String> iterator = danhSach.iterator();
        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void themPhanTuTuSucChuaBangKhong() {
        DanhSachMang<Integer> danhSach = new DanhSachMang<>(0);
        assertEquals(0, danhSach.capacity());

        danhSach.add(10);

        assertEquals(1, danhSach.size());
        assertTrue(danhSach.capacity() >= danhSach.size());
        assertEquals(Integer.valueOf(10), danhSach.get(0));
    }

    @Test
    void nullLaPhanTuHopLeVaKhongPhaiDauHieuKetThuc() {
        DanhSachMang<String> danhSach = new DanhSachMang<>(4);
        danhSach.add(null);
        danhSach.add("B");

        Iterator<String> iterator = danhSach.iterator();
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void xoaGiamSizeNhungKhongBatBuocGiamCapacity() {
        DanhSachMang<String> danhSach = new DanhSachMang<>(6);
        danhSach.add("An");
        danhSach.add("Binh");
        danhSach.add("Chi");

        int capacityTruocKhiXoa = danhSach.capacity();
        assertEquals("Binh", danhSach.removeAt(1));

        assertEquals(2, danhSach.size());
        assertEquals(capacityTruocKhiXoa, danhSach.capacity());
        assertEquals("Chi", danhSach.get(1));
    }

    @Test
    void thayDoiCauTrucKhiDuyetBiPhatHien() {
        DanhSachMang<String> danhSach = new DanhSachMang<>();
        danhSach.add("An");
        Iterator<String> iterator = danhSach.iterator();

        danhSach.add("Binh");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

In addition to the tests above, test negative indices, an index equal to `size`, removing the first and last elements, clearing everything and adding again, as well as multiple iterators created at different times. Do not assert an exact capacity after growth if the growth factor is an internal detail; simply verify that capacity is large enough to hold `size` elements and that the iterator returns the expected sequence of elements.

## 8. Common Mistakes and Rules of Thumb

| Mistake | Result | Fix |
| --- | --- | --- |
| Using `elements.length` as the traversal bound | Iterator steps into slots that do not belong to the collection | Use `cursor < size` |
| Treating `null` as an end marker | Cannot traverse collections that allow `null` elements | Use `size` to define the logical range |
| Incrementing `size` before ensuring capacity | May expose a position that does not exist yet | Expand the array first, write the element, then increment `size` |
| Removing without decrementing `size` | Old element remains within the logical range | Shift elements, decrement `size`, and clear the last reference |
| Assuming element removal automatically shrinks capacity | Confuses content management with memory management | Keep capacity or shrink through a separate operation |
| Not detecting structural changes during traversal | Iterator may use positions that are no longer valid | Publish a policy and consider fail-fast |

When designing an array-based collection, treat `size` as the boundary of valid data and `capacity` as the available storage resource. The collection maintains both values; the iterator uses only `size` to decide whether there are more elements to return. This clear separation lets insertion, removal, array expansion, and sequential traversal work together without exposing spare slots to client code.
