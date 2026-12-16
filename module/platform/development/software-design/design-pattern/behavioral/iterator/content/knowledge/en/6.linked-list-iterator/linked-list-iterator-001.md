# Storing the Next Node Reference Instead of a Random-Access Index

A linked list stores each element in a node, and each node holds a reference to the next node. Because elements do not reside contiguously in memory like an array, a linked list iterator does not need to increment an index to find the next element. It only needs to keep **a reference to the node to be returned on the next turn**.

When `next()` is called, the iterator retrieves the data from the node it holds and advances the reference to `node.next`. This operation runs in constant time without traversing from the head of the list to locate an element by index. This is the natural way to represent traversal state for a singly linked list.

After this lesson, you will be able to:

- Explain why a linked list iterator should hold a node reference instead of an index.
- Implement `Iterator<E>` for a singly linked list with `hasNext()` and `next()`.
- Traverse sequentially in O(1) per element retrieval.
- Implement `remove()` by maintaining a reference to the node preceding the last returned node.
- Detect structural modifications outside the iterator and test edge cases.

## 1. Node Structure and Iterator Path

In a singly linked list, each node holds data and a reference to the next node. The list holds a reference to the first node (`head`), may also hold the last node (`tail`) to append elements in O(1), along with the element count (`size`).

```text
head
  |
  v
+-------+    +-------+    +-------+
| A | o----->| B | o----->| C | o-----> null
+-------+    +-------+    +-------+
                                  ^
                                 tail
```

The iterator starts with `nextNode = head`. On each call to `next()`, it returns the data of `nextNode`, then updates `nextNode = nextNode.next`.

```text
Initial:          nextNode -> A -> B -> C -> null
next() returns A:            nextNode -> B -> C -> null
next() returns B:                       nextNode -> C -> null
next() returns C:                                  nextNode -> null
hasNext(): false
```

There is no need to find the `i`-th node from the head of the list. The `nextNode` reference already points directly to the next node. Therefore, `hasNext()` only needs to check `nextNode != null`, while `next()` retrieves the element and advances the reference to the subsequent node.

## 2. Why Indexing Is Unsuitable for Linked List Traversal

With an array, the element at index `i` can be accessed directly. With a singly linked list, to retrieve the element at index `i`, the program must walk from `head` through each link until reaching that position. Index-based access therefore costs O(n) in the worst case.

If you write a loop like the following and `get(i)` has to traverse from `head` every time, the total cost can be O(n²):

```java
for (int i = 0; i < danhSach.size(); i++) {
    xuLy(danhSach.get(i));
}
```

The iterator retains a reference to the current node, so it traverses each link only once:

```java
for (String giaTri : danhSach) {
    xuLy(giaTri);
}
```

For a full traversal of n elements, the iterator has an overall cost of O(n) and O(1) per `next()` call. It does not make random access on a linked list O(1); rather, it eliminates the need for random access in sequential traversal algorithms.

| Operation | Array list | Singly linked list |
| --- | --- | --- |
| Get element by index | O(1) | O(n) |
| Move to the next element when position is known | O(1) by incrementing index | O(1) via `next` reference |
| Full traversal with an iterator | O(n) | O(n) |
| Extra memory of a simple iterator | One index | One node reference |

## 3. Implementing a Singly Linked List and Its Iterator

The example below builds `DanhSachLienKet<E>` with operations to append at the end, retrieve by index to illustrate linear cost, clear the entire list, and create an iterator. The inner iterator class holds a reference to the next node. It also keeps the state needed to support removing the last returned node and checking for external structural modifications.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DanhSachLienKet<E> implements Iterable<E> {
    private static final class Node<E> {
        private final E item;
        private Node<E> next;

        private Node(E item) {
            this.item = item;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void addLast(E element) {
        Node<E> newNode = new Node<>(element);
        if (tail == null) {
            head = newNode;
        } else {
            tail.next = newNode;
        }
        tail = newNode;
        size++;
        modCount++;
    }

    public E get(int index) {
        checkElementIndex(index);
        Node<E> current = head;
        for (int i = 0; i < index; i++) {
            current = current.next;
        }
        return current.item;
    }

    public void clear() {
        head = null;
        tail = null;
        size = 0;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("Index: " + index);
        }
    }

    private final class Itr implements Iterator<E> {
        private Node<E> nextNode = head;
        private Node<E> previousToNext;
        private Node<E> lastReturned;
        private Node<E> previousToLastReturned;
        private int expectedModCount = modCount;

        @Override
        public boolean hasNext() {
            checkForComodification();
            return nextNode != null;
        }

        @Override
        public E next() {
            checkForComodification();
            if (nextNode == null) {
                throw new NoSuchElementException();
            }

            lastReturned = nextNode;
            previousToLastReturned = previousToNext;
            nextNode = nextNode.next;
            previousToNext = lastReturned;
            return lastReturned.item;
        }

        @Override
        public void remove() {
            if (lastReturned == null) {
                throw new IllegalStateException();
            }
            checkForComodification();

            if (previousToLastReturned == null) {
                head = lastReturned.next;
            } else {
                previousToLastReturned.next = lastReturned.next;
            }

            if (tail == lastReturned) {
                tail = previousToLastReturned;
            }

            lastReturned.next = null;
            size--;
            modCount++;
            previousToNext = previousToLastReturned;
            lastReturned = null;
            previousToLastReturned = null;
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

In the example, `nextNode` is a direct reference to the node that will be returned on the next call to `next()`. It replaces an index and avoids searching for the node from the head of the list. `hasNext()` checks whether this reference is non-null.

The two references `previousToNext` and `previousToLastReturned` are used to support `remove()`. A singly linked list only has forward links, so removing a node from the chain requires updating the link of the node preceding it. The iterator remembers the node before the last returned element to perform this operation in O(1).

## 4. Tracking Pointers and Removing the Last Returned Element

The iterator maintains several coordinating pieces of state:

| Field | Meaning |
| --- | --- |
| `nextNode` | The node to be returned on the next call to `next()` |
| `previousToNext` | The node preceding `nextNode`, if any |
| `lastReturned` | The node returned by the most recent call to `next()` |
| `previousToLastReturned` | The node preceding `lastReturned`, if any |
| `expectedModCount` | The structural version expected by the iterator |

Suppose the list is `A -> B -> C`. After two calls to `next()`, the iterator has returned `A` and then `B`; `nextNode` points to `C`, `lastReturned` points to `B`, and `previousToLastReturned` points to `A`.

When `remove()` is called, the iterator connects `A.next` directly to `C`. It does not need to search for node `A` again because it already holds that reference. After removal, `previousToNext` must revert to `A`, because `A` is now the node preceding `nextNode` (`C`). Failing to update this reference can cause subsequent removals to corrupt the link chain or skip elements.

The state rules for `remove()` match Java's `Iterator` contract:

- Can only be called after a call to `next()`.
- Each call to `next()` permits only one corresponding call to `remove()`.
- Calling `remove()` before `next()` or twice consecutively throws `IllegalStateException`.
- After removal, `nextNode` still points to the next unreturned element.

In the example, removing the last node also updates `tail` to the preceding node. If the only node is removed, both `head` and `tail` become `null`. These cases must be tested because a bug in updating `head` or `tail` can cause subsequent additions to produce an inconsistent list.

## 5. Detecting Structural Modifications While the Iterator Is Active

An iterator holds references to nodes of a linked structure. If external code adds a node or clears the entire list while the iterator is running, the path the iterator expects may no longer be valid.

The example uses `modCount` to detect structural changes:

1. The list increments `modCount` after each structural operation such as `addLast()` or `clear()`.
2. The iterator records the current value in `expectedModCount` when created.
3. Before checking or returning an element, the iterator compares the two values.
4. If they differ, the iterator throws `ConcurrentModificationException`.

When the iterator itself removes an element via `remove()`, it increments `modCount` along with the list and updates `expectedModCount`. As a result, modifications performed by the iterator itself are not treated as external changes.

Fail-fast is a best-effort error-detection mechanism. It is not a lock, does not guarantee detection of all changes, and does not make the list safe for concurrent access across multiple threads. If concurrent reads and writes are required, the application must use synchronization or a data structure with an appropriate concurrency policy.

An iterator referencing nodes directly does not imply a snapshot iterator. In this example, the iterator fails fast upon detecting structural changes. A snapshot design must copy or store a separate snapshot of the data, with different memory and time costs.

## 6. Using the Iterator and Comparing with Indexed Access

Creating a list and traversing sequentially:

```java
DanhSachLienKet<String> ten = new DanhSachLienKet<>();
ten.addLast("An");
ten.addLast("Binh");
ten.addLast("Chi");

for (String giaTri : ten) {
    System.out.println(giaTri);
}
```

The `for-each` loop calls `iterator()` to obtain a traversal, then uses the `hasNext()` and `next()` protocol. Client code does not need to know which node holds each element.

You can use `get(index)` if the problem genuinely requires accessing a specific position. However, with a singly linked list, each call to `get(index)` must walk from `head` to that position. Looping `get(i)` over all indices can result in quadratic total cost. When all elements need to be processed in order, an iterator is the more suitable choice.

Each call to `iterator()` creates a new `Itr` instance. Therefore, two iterators can traverse the list simultaneously at different positions:

```java
Iterator<String> a = ten.iterator();
Iterator<String> b = ten.iterator();

System.out.println(a.next()); // An
System.out.println(a.next()); // Binh
System.out.println(b.next()); // An
```

The cursor of `a` does not alter the cursor of `b`. This is why traversal state must reside in the iterator object rather than in a shared `current` field on the list.

## 7. Testing Edge Cases

A test suite should verify traversal order, termination state, removal capability, and behavior when the list changes. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DanhSachLienKetTest {
    @Test
    void duyetTheoThuTuLienKet() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        list.addLast("B");
        list.addLast("C");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void haiIteratorCoTrangThaiDocLap() {
        DanhSachLienKet<Integer> list = new DanhSachLienKet<>();
        list.addLast(1);
        list.addLast(2);

        Iterator<Integer> a = list.iterator();
        Iterator<Integer> b = list.iterator();

        assertEquals(Integer.valueOf(1), a.next());
        assertEquals(Integer.valueOf(1), b.next());
        assertEquals(Integer.valueOf(2), a.next());
        assertEquals(Integer.valueOf(2), b.next());
    }

    @Test
    void removeNutGiuaKhongBoQuaNutKeTiep() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        list.addLast("B");
        list.addLast("C");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);

        assertEquals("C", iterator.next());
        assertEquals(2, list.size());
        assertEquals("A", list.get(0));
        assertEquals("C", list.get(1));
    }

    @Test
    void removeNutDauVaNutCuoiCapNhatHeadTail() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        list.addLast("B");
        list.addLast("C");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        iterator.remove();

        assertEquals(1, list.size());
        assertEquals("B", list.get(0));
        list.addLast("D");
        assertEquals("D", list.get(1));
    }

    @Test
    void removeNutDuyNhatLamRongDanhSach() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");

        Iterator<String> iterator = list.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertTrue(list.isEmpty());
        assertFalse(iterator.hasNext());
        list.addLast("B");
        assertEquals("B", list.get(0));
    }

    @Test
    void iteratorRongVaRemoveSaiTrangThai() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        Iterator<String> iterator = list.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void thayDoiDanhSachTuBenNgoaiBiPhatHien() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast("A");
        Iterator<String> iterator = list.iterator();

        list.addLast("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void phanTuNullVanDuocDuyet() {
        DanhSachLienKet<String> list = new DanhSachLienKet<>();
        list.addLast(null);
        list.addLast("B");

        Iterator<String> iterator = list.iterator();
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
```

In addition to the tests in the example, test a single-node list, removing the sole node, calling `remove()` twice in a row, calling `next()` after exhaustion, and creating a new iterator after `clear()`. If multiple threads read and write, tests must be based on the chosen synchronization policy or collection; do not treat `ConcurrentModificationException` as a synchronization mechanism.

## 8. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using an index and calling `get(i)` in a loop | Can cause O(n²) total cost | Traverse using a node reference in the iterator |
| Restarting the iterator from `head` on each `next()` | Repeats the first element or traverses very slowly | Store `nextNode` and update it to `nextNode.next` |
| Using a shared `current` pointer in the list | Traversals interfere with each other | Create separate state inside each iterator |
| Removing a node without relinking the preceding node | The link chain breaks | Remember the preceding node and update `previous.next` |
| Removing the last node without updating `tail` | The next append at the end may link incorrectly | Set `tail` to the preceding node |
| Not adjusting references after `remove()` | Traversal may skip the next node | Set `previousToNext` to the node preceding the removed node |
| Treating fail-fast as thread-safe | Race conditions can still occur | Use synchronization or an appropriate concurrent data structure |

A singly linked list iterator works efficiently when it holds a direct reference to the next node. The collection is responsible for managing nodes and maintaining links; the iterator is responsible for tracking the path of a single traversal. When these two responsibilities are clear, sequential traversal requires no random access and each step to the next node takes a single link follow.
