# Separating Collection Management from Cursor Movement

When designing a custom collection, you must clearly separate two responsibilities: **the collection manages the data and operations on that data**, while **the iterator manages the position of a single traversal**. The collection knows how to add, retrieve, remove, and store elements. The iterator knows where the next element is in the current traversal and when the traversal ends.

This separation allows client code to traverse data without depending on arrays, linked lists, or other internal structures. It also lets multiple iterators operate independently over the same collection, even in nested loops.

After this lesson, you can:

- Identify the responsibilities of a custom collection class and an iterator.
- Design a collection that implements `Iterable<E>` and creates a new iterator for each traversal.
- Place the traversal cursor inside the iterator rather than storing a shared cursor in the collection.
- Implement an iterator for an array-backed custom collection and handle deletion via `Iterator.remove()`.
- Choose an appropriate policy when the collection is modified during traversal and test edge cases.

## 1. Two Distinct Responsibilities

A collection typically provides data management operations such as adding elements, accessing by position, removing elements, checking size, and maintaining storage invariants. An iterator provides a way to step through elements in a specific order.

| Component | Primary responsibility | Typical owned state |
| --- | --- | --- |
| Custom collection | Manage elements, allocate memory, enforce invariants, and provide domain operations | Array or linked nodes, element count, structural modification info |
| Iterator | Advance through elements and return the next element in traversal order | Current cursor or index, last returned element, recorded structural version |
| Client code | Request a traversal from the collection and process each element | Needs no knowledge of the internal storage structure |

For example, a `DanhSachTuTao<E>` can store elements in an array. The collection is responsible for resizing the array when needed, checking bounds, and shifting elements upon removal. The iterator only needs to keep the index of the next element. If the array is later replaced by a linked list, client code can still use `for-each` or `Iterator<E>` as before.

This is the practical meaning of separating collection management from cursor movement: each component can change its internal implementation without forcing changes in the other.

## 2. Using `Iterable<E>` to Provide Traversal

In Java, `Iterable<E>` is the interface for an object that can supply an iterator:

```java
public interface Iterable<E> {
    Iterator<E> iterator();
}
```

The custom collection implements `Iterable<E>` and creates an iterator when requested. `Iterator<E>` represents a specific traversal with core operations:

- `hasNext()` checks whether there are remaining elements to read.
- `next()` returns the next element and advances the traversal state.
- `remove()` can remove the element most recently returned if the iterator supports this operation.

Crucially, each call to `iterator()` should create a new iterator instance with its own traversal state. Do not place a single `cursor` on the collection object for all loops to share.

Example of the problem when the collection owns a shared cursor:

```java
// Error-prone design: the cursor belongs to the collection.
class TapHopSai<E> {
    private int cursor;

    E next() {
        // Every traversal mutates the same cursor.
        return layPhanTu(cursor++);
    }

    // layPhanTu(...) and other operations omitted.
}
```

If two loops share `TapHopSai`, the inner loop can advance the position being used by the outer loop. The two traversals are no longer independent. With separate iterators, each traversal has its own cursor:

```text
Collection: [ An ] [ Bình ] [ Chi ]
               ^
Iterator A: cursor = 0
Iterator B: cursor = 0

Iterator A.next() -> An       A.cursor = 1, B.cursor = 0
Iterator B.next() -> An       A.cursor = 1, B.cursor = 1
Iterator A.next() -> Bình     A.cursor = 2, B.cursor = 1
```

Two iterators can traverse the same collection at their own pace. Client code can also nest `for-each` loops without saving or restoring a global cursor.

## 3. Example: Custom Collection Storing Elements in an Array

The following example builds a simple list that can add, access, and remove elements by index. The collection holds the array and element count; the inner iterator holds the cursor, the most recently returned element, and the structural version it observed.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DanhSachTuTao<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public DanhSachTuTao() {
        this(8);
    }

    public DanhSachTuTao(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity cannot be negative");
        }
        elements = new Object[initialCapacity];
    }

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
        checkIndex(index);
        return (E) elements[index];
    }

    public E removeAt(int index) {
        checkIndex(index);
        E removed = get(index);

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

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private void ensureCapacity(int requiredCapacity) {
        if (requiredCapacity <= elements.length) {
            return;
        }

        int doubledCapacity = elements.length == 0 ? 1 : elements.length * 2;
        int newCapacity = Math.max(requiredCapacity, doubledCapacity);
        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("Index: " + index);
        }
    }

    private final class Itr implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

        @Override
        public boolean hasNext() {
            return cursor < size;
        }

        @Override
        public E next() {
            checkForComodification();
            int index = cursor;
            if (index >= size) {
                throw new NoSuchElementException();
            }

            cursor = index + 1;
            lastReturned = index;
            return get(index);
        }

        @Override
        public void remove() {
            if (lastReturned < 0) {
                throw new IllegalStateException();
            }
            checkForComodification();

            DanhSachTuTao.this.removeAt(lastReturned);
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
```

In this example, `elements`, `size`, `add()`, `get()`, and `removeAt()` belong to the collection. The iterator does not know how to resize the array or shift elements upon removal; it calls back into the collection's `removeAt()` operation when it needs to remove the element just returned.

Conversely, `cursor` and `lastReturned` belong to the iterator. They describe a single traversal, not shared state of the list. Each new `Itr` instance starts with `cursor = 0`, so two iterators on the same list do not alter each other's position.

## 4. Why Does the Iterator Need to Track the Structural Version?

A traversal relies on the collection's structure at the time it started. If external code adds or removes elements while the iterator is active, the `cursor` index may no longer point to the intended position. One way to detect this situation is a structural modification counter:

- The collection increments `modCount` after each structural modification, such as `add()` or `removeAt()`.
- The iterator records that value into `expectedModCount` when created.
- Before returning or removing an element, the iterator compares the two values.
- If the two values differ, the iterator throws `ConcurrentModificationException` to signal that the traversal was affected by an external change.

This is a fail-fast mechanism. It helps detect certain usage errors, but it is not a synchronization lock and does not make the collection thread-safe when multiple threads access it concurrently. By Java contract, fail-fast is only best-effort; programs must not rely on the exception being thrown in every modification scenario.

In the example, `hasNext()` only compares `cursor` with `size`; `next()` and `remove()` check `modCount`. This is an implementation choice similar to the iterators of several standard collections. A custom iterator may also check in `hasNext()` if earlier detection is desired, provided that behavior is documented clearly.

When the iterator removes an element itself via `remove()`, it updates `expectedModCount` after the collection completes the operation. That way, the iterator knows the change that just occurred was requested by itself. It also moves `cursor` back to the removed index because subsequent elements shifted left. Without this adjustment, the iterator could skip the element that just shifted into that slot.

## 5. Using the Collection and Independent Iterators

The collection can be used through its data management API or through its traversal protocol:

```java
DanhSachTuTao<String> ten = new DanhSachTuTao<>();
ten.add("An");
ten.add("Bình");
ten.add("Chi");

// Access by position through the collection's API.
System.out.println(ten.get(1)); // Bình

// Traverse via Iterable using for-each.
for (String giaTri : ten) {
    System.out.println(giaTri);
}

// Two iterators maintain two separate positions.
Iterator<String> iteratorA = ten.iterator();
Iterator<String> iteratorB = ten.iterator();

System.out.println(iteratorA.next()); // An
System.out.println(iteratorA.next()); // Bình
System.out.println(iteratorB.next()); // An
```

Each call to `ten.iterator()` creates a new traversal from the beginning. `iteratorA` has advanced two elements, yet `iteratorB` still starts at the first element. This lets two pieces of code traverse the same collection without coordinating cursors.

The iterator can also be used to remove elements during traversal:

```java
Iterator<String> iterator = ten.iterator();

while (iterator.hasNext()) {
    String giaTri = iterator.next();
    if (giaTri.startsWith("B")) {
        iterator.remove();
    }
}
```

`remove()` only deletes the element returned by the most recent `next()` call. Calling `remove()` before the first `next()`, or calling it twice in a row without an intervening `next()`, throws `IllegalStateException`. If a collection does not want to support removal through its iterator, `remove()` can throw `UnsupportedOperationException`; it is an optional operation of `Iterator`.

## 6. Design Decisions to Align On

When building a custom collection, decide and document the following points:

| Design question | Approach |
| --- | --- |
| Who owns the storage structure? | The collection; do not return internal arrays or nodes directly to client code |
| Who owns the traversal position? | Each iterator; do not store a shared cursor on the collection |
| Does each `iterator()` call create a new traversal? | Usually yes; a new iterator's state starts independently |
| What is the traversal order? | Explicitly state index order, link order, sorted order, or another rule |
| Does the iterator support `remove()`? | Support only when the last returned element can be identified accurately and cursor state updated |
| What if the collection changes during traversal? | Choose a fail-fast, snapshot, or other policy and document its limits |
| Is there concurrent access? | Use proper synchronization or concurrent structures; fail-fast does not replace thread safety |

Do not let the iterator depend on storage details by exposing internal arrays directly or requiring client code to increment indices itself. Doing so pushes traversal responsibility back onto callers and makes changing the collection's structure difficult.

If the collection has list semantics and needs bidirectional traversal, consider implementing `List<E>` or providing a `ListIterator<E>`. If only unidirectional sequential traversal is needed, `Iterable<E>` together with `Iterator<E>` is usually a simpler interface. Avoid implementing operations that make no sense for the data structure just to make the API look complete.

## 7. Testing the Separation Between Collection and Iterator

Tests must demonstrate both parts: the collection manages data properly, and each iterator maintains its own state accurately. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DanhSachTuTaoTest {
    @Test
    void haiIteratorCoViTriDocLap() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        danhSach.add("Binh");

        Iterator<String> a = danhSach.iterator();
        Iterator<String> b = danhSach.iterator();

        assertEquals("An", a.next());
        assertEquals("An", b.next());
        assertEquals("Binh", a.next());
        assertFalse(a.hasNext());
        assertTrue(b.hasNext());
    }

    @Test
    void iteratorRemoveKhongBoQuaPhanTuKeTiep() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        danhSach.add("Binh");
        danhSach.add("Chi");

        Iterator<String> iterator = danhSach.iterator();
        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        iterator.remove();

        assertEquals("Chi", iterator.next());
        assertEquals(2, danhSach.size());
        assertEquals("An", danhSach.get(0));
        assertEquals("Chi", danhSach.get(1));
    }

    @Test
    void nextSauKhiCanNemNgoaiLe() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        Iterator<String> iterator = danhSach.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void thayDoiCauTrucTuBenNgoaiDuocPhatHienKhiNext() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        Iterator<String> iterator = danhSach.iterator();

        danhSach.add("Binh");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void removeChiHopLeSauNextVaChiMotLan() {
        DanhSachTuTao<String> danhSach = new DanhSachTuTao<>();
        danhSach.add("An");
        Iterator<String> iterator = danhSach.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertTrue(danhSach.isEmpty());
    }
}
```

Beyond the cases above, test an empty collection, a single-element collection, `null` values if supported, negative or out-of-bounds indices, removing the first/middle/last element, and a new iterator created after the collection has changed. If traversal order is guaranteed, verify that exact order. If order is not guaranteed, do not write tests that depend on an accidental order.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing the traversal cursor on the collection | Loops interfere with one another | Create a separate iterator for each traversal |
| Returning the internal array directly | Client code can break storage invariants | Expose only public operations and an iterator |
| Letting the iterator mutate the array directly | Storage logic is duplicated in multiple places | Delegate removal to the collection |
| Failing to adjust cursor after `remove()` | Can skip the element that shifted into place | Reset cursor to the index of the removed element |
| Not detecting external modifications | Iterator may read wrong positions after structure changes | Choose a consistent policy and use an appropriate detection mechanism |
| Treating fail-fast as thread-safe | Race conditions remain under concurrent access | Synchronize or use concurrent data structures |

A good design keeps storage invariants in one place and traversal state in one place. When these two responsibilities are cleanly separated, the collection can change how it manages data while client code continues using the same `Iterable`/`Iterator` protocol.
