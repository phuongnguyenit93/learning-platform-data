# Designing the Cursor for a Doubly Linked List

When implementing an Iterator for a doubly linked list, the traversal cursor needs to move across nodes using both `next` and `prev` links. Unlike an array, a linked list does not need an index to locate the next element. An iterator can hold a reference to the node that `next()` will return, while using the backward link to support `previous()`.

For `ListIterator`, the clearest mental model is to view the cursor as a **gap sitting between two nodes**. The `next` pointer references the node to the right of that gap; the node to the left is found via `next.prev`. Calling `next()` shifts the gap one node to the right. Calling `previous()` shifts the gap one node to the left.

This model clarifies the iterator's state during bidirectional traversal, inserting an element at the cursor position, or removing the last returned element. It also avoids updating two independent pointers for both sides simultaneously: a single `next` reference combined with the nodes' `prev`/`next` links suffices to define the current gap.

## Nodes and Dual Links

Each node in a doubly linked list contains three components:

- **item**: the stored value.
- **next**: reference to the next node.
- **prev**: reference to the preceding node.

If the list holds elements A, B, and C, the links take the form:

~~~text
header <-> A <-> B <-> C <-> trailer
~~~

In this example, `header` and `trailer` are two sentinel nodes. They do not hold domain elements. `header.next` points to the first node, and `trailer.prev` points to the last node. For an empty list:

~~~text
header <-> trailer
~~~

Sentinels reduce special-case branches at the front and back of the list. When inserting before the first node, the preceding node is always `header`. When inserting after the last node, the following node is always `trailer`. Node-linking code can use the exact same algorithm for the front, middle, and back of the list.

A crucial invariant is that all bidirectional links must be consistent:

- If `x.next` is `y`, then `y.prev` must be `x`.
- If `x.prev` is `y`, then `y.next` must be `x`.
- `header.prev` and `trailer.next` must not be used to traverse elements; `header.next` and `trailer.prev` mark the two ends of the list.
- For an empty list, `header.next == trailer` and `trailer.prev == header`.

If an operation updates `next` but forgets to update `prev`, forward traversal may still work while backward traversal breaks. Therefore, every insertion and removal must update both directions of the link.

## Cursor as a Gap Between Two Nodes

Suppose the list contains A, B, and C. When creating a `ListIterator` at position 1, the cursor sits between A and B:

~~~text
A <-> B <-> C
     ^
     cursor
~~~

In this model, the node that `next()` will return is B. The node that `previous()` will return is A. We can describe the cursor with a single reference:

- **next** is the node immediately after the cursor.
- **next.prev** is the node immediately before the cursor.

When `next()` is called, the iterator returns node `next` and advances `next` to `next.next`. When `previous()` is called, the iterator grabs `next.prev`, returns that node, and sets `next` back to the just-returned node. Thus, `next` always identifies the element that the next `next()` call will return.

Example with A, B, C:

| Operation | Returned node | `next` node after operation | Cursor position |
|---|---|---|---|
| Create iterator at index 0 | None yet | A | Before A |
| `next()` | A | B | Between A and B |
| `next()` | B | C | Between B and C |
| `previous()` | B | B | Between A and B |
| `next()` | B | C | Between B and C |

A common point of confusion is that after `previous()`, the just-returned node also becomes the `next` node. This is correct because the cursor has shifted left across that node: if `next()` is called immediately, the iterator must return the very node that `previous()` just returned.

## Needing lastReturned to Perform remove()

The `next` reference represents the upcoming position, not necessarily the node the iterator just returned. Therefore, to support `remove()`, the iterator also needs **lastReturned**:

- `next`: the node to be returned next by `next()`.
- `lastReturned`: the node most recently returned successfully by `next()` or `previous()`.

When the iterator is first created, `lastReturned` is `null` because no element is eligible for removal or replacement yet. After a successful `next()` or `previous()`, `lastReturned` points to the just-returned node. If `remove()` or `add()` is called, `lastReturned` is reset to `null` to prevent invalid `set`/`remove` calls before the next move.

For `ListIterator`, `remove()` must delete the most recently returned element regardless of whether it was retrieved via `next()` or `previous()`. How the pointer is adjusted depends on the last direction of movement:

- **Most recent move was `next()`:** after `next()`, the `next` pointer has already moved to the subsequent node. Removing `lastReturned` does not change the `next` reference, though the cursor index decreases by one if the iterator tracks indices.
- **Most recent move was `previous()`:** after `previous()`, `next` is pointing directly to `lastReturned`. Before removing that node, `next` must advance to `lastReturned.next` so the gap remains in the right place after the node is unlinked.

In a linked list, remaining nodes do not need to be shifted like in an array. We only need to connect the preceding node to the following node, then detach the removed node from the list. Still, `next` must be adjusted according to the movement direction so the next `next()`/`previous()` call neither skips nor repeats an element.

## Updating Links During Insertion and Removal

Suppose we need to insert node X between A and B. Before the operation:

~~~text
A <-> B
~~~

After the operation:

~~~text
A <-> X <-> B
~~~

Four references must be updated: `X.prev = A`, `X.next = B`, `A.next = X`, and `B.prev = X`. Updating only X's two references without relinking A and B breaks the list.

When removing X, do the reverse: `A.next = B` and `B.prev = A`. Afterward, `X.prev` and `X.next` can be set to `null` so the detached node no longer holds references to nodes in the list. If the removed node is `lastReturned`, the iterator must set `lastReturned` to `null`.

With sentinels, the general insertion algorithm is **insert before a `successor` node**:

1. `predecessor = successor.prev`.
2. Create a new node with `prev = predecessor` and `next = successor`.
3. `predecessor.next` points to the new node.
4. `successor.prev` points to the new node.

Algorithm to remove a non-sentinel node:

1. `predecessor = node.prev` and `successor = node.next`.
2. `predecessor.next` points to `successor`.
3. `successor.prev` points to `predecessor`.
4. Decrement `size`, increment `modCount`, and clear references inside the detached node.

These operations take O(1) time once a reference to the node to insert before or remove is available. Finding a node by index still requires walking links, costing O(min(i, n - i)) if starting from whichever end is closer.

## Example: Doubly Linked List with ListIterator

The class below implements a minimal doubly linked list. The two sentinels `header` and `trailer` always exist; `ListIterator` holds `next`, `lastReturned`, and the cursor index to support `nextIndex()`/`previousIndex()`.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.ListIterator;
import java.util.NoSuchElementException;

public final class DoublyLinkedList<E> implements Iterable<E> {
    private static final class Node<E> {
        E item;
        Node<E> prev;
        Node<E> next;

        Node(E item) {
            this.item = item;
        }
    }

    private final Node<E> header = new Node<>(null);
    private final Node<E> trailer = new Node<>(null);
    private int size;
    private int modCount;

    public DoublyLinkedList() {
        header.next = trailer;
        trailer.prev = header;
    }

    public int size() {
        return size;
    }

    public void add(E element) {
        linkBefore(element, trailer);
    }

    private void linkBefore(E element, Node<E> successor) {
        Node<E> predecessor = successor.prev;
        Node<E> node = new Node<>(element);

        node.prev = predecessor;
        node.next = successor;
        predecessor.next = node;
        successor.prev = node;

        size++;
        modCount++;
    }

    private E unlink(Node<E> node) {
        Node<E> predecessor = node.prev;
        Node<E> successor = node.next;

        predecessor.next = successor;
        successor.prev = predecessor;

        E element = node.item;
        node.item = null;
        node.prev = null;
        node.next = null;

        size--;
        modCount++;
        return element;
    }

    private Node<E> nodeAt(int index) {
        if (index < (size >> 1)) {
            Node<E> node = header.next;
            for (int i = 0; i < index; i++) {
                node = node.next;
            }
            return node;
        }

        Node<E> node = trailer;
        for (int i = size; i > index; i--) {
            node = node.prev;
        }
        return node;
    }

    private void checkPositionIndex(int index) {
        if (index < 0 || index > size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    public ListIterator<E> listIterator(int index) {
        checkPositionIndex(index);
        Node<E> next = index == size ? trailer : nodeAt(index);
        return new ListItr(next, index);
    }

    public ListIterator<E> listIterator() {
        return listIterator(0);
    }

    @Override
    public Iterator<E> iterator() {
        return listIterator(0);
    }

    private final class ListItr implements ListIterator<E> {
        private Node<E> next;
        private Node<E> lastReturned;
        private int nextIndex;
        private int expectedModCount = modCount;
        private boolean lastMoveWasNext;

        ListItr(Node<E> next, int index) {
            this.next = next;
            this.nextIndex = index;
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return next != trailer;
        }

        @Override
        public E next() {
            checkForComodification();
            if (next == trailer) {
                throw new NoSuchElementException();
            }

            lastReturned = next;
            next = next.next;
            nextIndex++;
            lastMoveWasNext = true;
            return lastReturned.item;
        }

        @Override
        public boolean hasPrevious() {
            checkForComodification();
            return next.prev != header;
        }

        @Override
        public E previous() {
            checkForComodification();
            Node<E> previous = next.prev;
            if (previous == header) {
                throw new NoSuchElementException();
            }

            next = previous;
            lastReturned = previous;
            nextIndex--;
            lastMoveWasNext = false;
            return previous.item;
        }

        @Override
        public int nextIndex() {
            checkForComodification();
            return nextIndex;
        }

        @Override
        public int previousIndex() {
            checkForComodification();
            return nextIndex - 1;
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned == null) {
                throw new IllegalStateException();
            }

            if (lastMoveWasNext) {
                nextIndex--;
            } else {
                next = next.next;
            }

            DoublyLinkedList.this.unlink(lastReturned);
            lastReturned = null;
            expectedModCount = modCount;
        }

        @Override
        public void set(E element) {
            checkForComodification();
            if (lastReturned == null) {
                throw new IllegalStateException();
            }

            lastReturned.item = element;
        }

        @Override
        public void add(E element) {
            checkForComodification();
            linkBefore(element, next);
            nextIndex++;
            lastReturned = null;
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

In `ListItr`, **next** is the node immediately to the right of the cursor. When `next()` returns that node, the `next` reference advances to the subsequent node. When `previous()` returns the node to the left of the cursor, `next` moves back to the just-returned node. As a result, the cursor is always represented as a gap between two nodes, even when at the start or end of the list.

`lastReturned` holds the just-returned node so `set()` and `remove()` know which element to operate on. The `lastMoveWasNext` flag records the last movement direction, because `remove()` needs to know whether to adjust `next` or `nextIndex` after removal.

When `remove()` follows `next()`, `next` is already the successor, so only `nextIndex` needs to be decremented before unlinking the old node. When `remove()` follows `previous()`, `next` is the node being removed; `next` must advance to `next.next` before unlinking. In both cases, `lastReturned` is cleared so removal or `set` cannot be repeated without a new `next()`/`previous()`.

`add()` inserts the element right before the current `next` node—that is, at the cursor position. After insertion, the cursor shifts one position to the right, so `nextIndex` increments. `lastReturned` is set to `null` per the `ListIterator` contract: `set()` or `remove()` must not be called based on an element returned prior to `add()`.

`set()` replaces the value of `lastReturned` without changing the link structure, so it does not increment `modCount`. `add` and `remove` alter structure, so they increment `modCount`, and the iterator updates `expectedModCount` after valid modifications it performs itself.

## Tracing the Cursor Through Bidirectional Operations

Suppose the initial list is A, B, C and the iterator is created at index 1, between A and B:

| Operation | Return value | `next` after operation | `nextIndex` |
|---|---|---|---:|
| Initialize at index 1 | — | B | 1 |
| `next()` | B | C | 2 |
| `previous()` | B | B | 1 |
| `next()` | B | C | 2 |
| `remove()` after `next()` | — | C | 1 |
| `previous()` | A | A | 0 |

After `next()` returns B, the cursor sits between B and C. `previous()` returns B and moves the cursor back between A and B. The next `next()` returns B again. Removing B after this `next()` keeps the cursor before C and decrements `nextIndex` back to 1. Continuing traversal does not skip C.

With `previous()` followed by `remove()`, the pointer rule differs. If the cursor initially sits between B and C, `previous()` returns B and shifts the cursor between A and B. Removing B must advance `next` to C, while `nextIndex` remains 1 because the cursor still lies between A and C.

## Testing Boundaries and State Transitions

Tests must verify forward/backward operations, insertion/removal at the cursor, and invalid states. Example with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DoublyLinkedListTest {
    @Test
    void iteratorRongCoHaiBienDuyetDung() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        ListIterator<String> iterator = list.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void nextVaPreviousDiQuaCungMotCursor() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        ListIterator<String> iterator = list.listIterator(1);

        assertEquals("B", iterator.next());
        assertEquals(2, iterator.nextIndex());
        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeSauNextKhongBoQuaNodeKeTiep() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        ListIterator<String> iterator = list.listIterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(2, list.size());
    }

    @Test
    void removeSauPreviousDuyTriDungCursor() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        ListIterator<String> iterator = list.listIterator(2);
        assertEquals("B", iterator.previous());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(2, list.size());
    }

    @Test
    void addChenTaiCursorVaDichCursorSangPhai() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");
        list.add("C");

        ListIterator<String> iterator = list.listIterator(1);
        iterator.add("B");

        assertEquals(2, iterator.nextIndex());
        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeKhongHopLeVaSetKhongHopLeNemIllegalStateException() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");

        ListIterator<String> iterator = list.listIterator();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(
            IllegalStateException.class,
            () -> iterator.set("X")
        );

        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void phatHienThayDoiCauTrucTuBenNgoai() {
        DoublyLinkedList<String> list = new DoublyLinkedList<>();
        list.add("A");

        ListIterator<String> iterator = list.listIterator();
        list.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

The most important tests are the two cases of `remove()` after `next()` and after `previous()`. They confirm that the last movement direction determines how the cursor is adjusted. The `add()` test also verifies that the new element is inserted right at the gap and the cursor shifts right per the `ListIterator` contract.

Additionally, you should test an empty list, head/tail boundaries, `remove()` or `set()` before an element has been returned, consecutive removals, and structural modification outside the iterator. These tests help catch one-sided link updates or bugs that point the cursor to the wrong sentinel.

## Cost and Limitations

Once a node reference is held, `next()`, `previous()`, `add()`, and `remove()` all cost O(1). Creating an iterator at an arbitrary index requires locating the initial node; the example walks from whichever end is closer to that index, costing O(min(i, n - i)). `nextIndex` and `previousIndex` are O(1) because the iterator stores the cursor index alongside the node reference.

`modCount` and `expectedModCount` help detect certain structural modifications outside the iterator. The fail-fast mechanism is strictly best-effort, is not a thread-synchronization mechanism, and does not guarantee safety under concurrent multi-threaded access. If concurrent usage is needed, locking must be designed or a collection with an appropriate concurrency policy chosen.

A doubly linked list fits well when bidirectional movement and frequent insertions/removals at a known node are needed. If the application primarily accesses elements by index, a dynamic array may offer advantages in direct access and memory locality. Choosing a structure should be based on the dominant operations in the workload.

## Principles to Remember

- Represent the cursor as a gap between two nodes; `next` points to the node to the right of the gap.
- Use sentinels to unify operations at the head, middle, tail, and empty list.
- Keep `lastReturned` separate to know which node was most recently returned.
- After `next()`, `next` advances to the subsequent node; after `previous()`, `next` reverts to the returned node.
- `remove()` after `next()` leaves `next` unchanged and decrements `nextIndex`; `remove()` after `previous()` must advance `next` to its successor.
- Insertions and removals always update both `next` and `prev` on the two neighboring nodes.
- Update `expectedModCount` after valid structural modifications performed by the iterator.

An iterator for a doubly linked list is easy to reason about when the cursor clearly represents a position between two nodes and `lastReturned` separately tracks the just-returned node. These two pieces of state allow forward, backward, insertion, and removal operations to follow a unified contract without breaking the list's links.
