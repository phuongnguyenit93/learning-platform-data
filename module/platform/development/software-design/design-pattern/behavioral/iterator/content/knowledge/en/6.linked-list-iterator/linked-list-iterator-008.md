# Comparing the Same Iterator Protocol on Arrays and Linked Lists

Arrays and linked lists store elements very differently, yet clients can traverse both through the exact same `Iterator<E>` protocol. The client calls `hasNext()` to check whether elements remain and `next()` to receive the next element; if the iterator supports removal, the client can also call `remove()` to delete the just-received element.

The difference lies inside `ConcreteIterator`. An array iterator typically holds an index; a linked list iterator holds references to nodes and may also need a reference to the preceding node. How state is chosen directly affects traversal cost, removal cost, and the ability to continue from the right position after the collection changes.

## 1. Same Protocol, Different Storage Structures

An array stores elements in contiguous cells. An element's position is determined by its index. A linked list stores each element in a node; each node holds data and a link to the next node. In a doubly linked list, each node also has a backward link to the preceding node.

~~~text
Array:
index       0       1       2       3
         +-------+-------+-------+-------+
         |   A   |   B   |   C   |   D   |
         +-------+-------+-------+-------+

Singly linked list:
head
  |
  v
+---+---+    +---+---+    +---+---+    +---+------+
| A | o----->| B | o----->| C | o----->| D | null |
+---+---+    +---+---+    +---+---+    +---+------+
~~~

Both structures can expose the same interface type:

~~~java
Iterable<String> arrayValues = ...;
Iterable<String> linkedValues = ...;

for (String value : arrayValues) {
    System.out.println(value);
}

for (String value : linkedValues) {
    System.out.println(value);
}
~~~

The `for-each` loop works with `Iterable`, obtains an iterator, and traverses using the protocol. It does not need to know whether the data is stored in an array or in linked nodes.

The Iterator pattern separates two responsibilities:

- `Aggregate` manages the data structure and creates iterators.
- `ConcreteIterator` knows how to move through that structure and stores the state of a traversal.

Therefore, when the internal storage changes, the client can keep its code unchanged as long as the traversal contract stays the same.

## 2. State of an Array Iterator

For an array, the iterator can use an index to locate the next element. Common state fields:

| State | Meaning |
|---|---|
| `cursor` | Index of the element to be returned on the next `next()` call. |
| `lastReturned` | Most recently returned index, used when supporting `remove()`. |
| `expectedModCount` | Recorded structural version to detect external modifications. |

A simple iterator can be implemented as follows:

~~~java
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
        return elementAt(cursor++);
    }

    @Override
    public void remove() {
        checkForComodification();

        if (lastReturned < 0) {
            throw new IllegalStateException();
        }

        removeAt(lastReturned);
        cursor = lastReturned;
        lastReturned = -1;
        expectedModCount = modCount;
    }
}
~~~

Here, `removeAt(index)` shifts subsequent elements left, decrements the array size, clears the reference in the last slot, and increments `modCount`. Because elements have shifted, the iterator resets `cursor` to the removed position. The next element that shifted into that slot will be returned on the next `next()` call.

## 3. State of a Linked List Iterator

A linked list has no physical index for direct access to the next element. The iterator needs to hold a reference to the next node:

- `nextNode`: the node to be returned on the next call to `next()`.
- `lastReturned`: the most recently returned node.
- `lastReturnedPrev`: the node preceding `lastReturned`, necessary to unlink a node from a singly linked list.
- `nextNodePrev`: the node preceding `nextNode`, helping update state after removal.
- `expectedModCount`: structural version recorded by the iterator.

In a singly linked list, removing a node requires updating the link of its preceding node. If the removed node is the front of the list, update `head`; if it is the end of the list, update `tail`.

~~~text
Before removing B:

head
  |
  v
+---+---+    +---+---+    +---+---+
| A | o----->| B | o----->| C | null
+---+---+    +---+---+    +---+---+
  ^            ^
  |            |
lastReturnedPrev = A
lastReturned = B

After unlinking B:

head
  |
  v
+---+---+                 +---+---+
| A | o------------------>| C | null
+---+---+                 +---+---+
~~~

In a doubly linked list, each node has both `prev` and `next`; the iterator can detach the retrieved node by connecting its two neighboring nodes together. A singly linked list has no backward link, so the iterator must hold or locate the preceding node.

## 4. Implementing a Singly Linked List and Iterator with remove()

The example below builds `LinkedSequence<E>` with append and traversal operations. The iterator stores the next node together with its predecessor so it can remove the last returned element in constant time without searching from the head.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LinkedSequence<E> implements Iterable<E> {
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

    public void add(E item) {
        Node<E> node = new Node<>(item);

        if (tail == null) {
            head = node;
        } else {
            tail.next = node;
        }

        tail = node;
        size++;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new LinkedIterator();
    }

    private final class LinkedIterator implements Iterator<E> {
        private Node<E> nextNode = head;
        private Node<E> nextNodePrev;
        private Node<E> lastReturned;
        private Node<E> lastReturnedPrev;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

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

            lastReturnedPrev = nextNodePrev;
            lastReturned = nextNode;

            nextNode = nextNode.next;
            nextNodePrev = lastReturned;

            return lastReturned.item;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned == null) {
                throw new IllegalStateException(
                    "Must call next() successfully before remove()."
                );
            }

            if (lastReturnedPrev == null) {
                head = lastReturned.next;
            } else {
                lastReturnedPrev.next = lastReturned.next;
            }

            if (tail == lastReturned) {
                tail = lastReturnedPrev;
            }

            size--;
            modCount++;

            // nextNode is still the next element; update its predecessor.
            nextNodePrev = lastReturnedPrev;

            lastReturned = null;
            lastReturnedPrev = null;
            expectedModCount = modCount;
        }
    }
}
~~~

The state updates in `remove()` should be clearly understood:

1. Verify the iterator has not been modified externally.
2. Confirm a node has been returned by `next()`.
3. If the node to remove is at the head, advance `head` to the next node. Otherwise, connect the preceding node to the following node.
4. If the removed node is `tail`, update `tail` to the preceding node.
5. Decrement `size` and increment `modCount`.
6. Reset `nextNodePrev` to the preceding node just used. `nextNode` already points to the next element, so it does not need to move.
7. Clear `lastReturned` state to disallow removing twice.

Removing the head has `lastReturnedPrev == null`. Removing a middle node links the predecessor past the removed node. Removing the tail steps `tail` back to the predecessor. If the list had only one node, both `head` and `tail` become `null`.

Usage example:

~~~java
LinkedSequence<String> names = new LinkedSequence<>();
names.add("An");
names.add("Bình");
names.add("Chi");
names.add("Dũng");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.startsWith("B") || name.startsWith("D")) {
        iterator.remove();
    }
}

System.out.println(names.size()); // 2
~~~

## 5. Same Contract, Different Costs

The Iterator protocol is identical, but internal operations have costs depending on the data structure.

| Operation | Dynamic array | Singly linked list | Doubly linked list |
|---|---|---|---|
| Get next element with an iterator | O(1) | O(1) | O(1) |
| Traverse all n elements | O(n) | O(n) | O(n) |
| Access by index | O(1) | O(n) | O(n) |
| Remove the just-traversed element | O(n) due to array shifting | O(1) if iterator holds predecessor; O(n) if predecessor must be searched | O(1) when iterator holds the node to remove |
| Extra memory per element | No node links needed | One `next` reference | Two `prev`/`next` references |

These complexities describe typical structures. Removal time for the singly linked list is O(1) in the example because the iterator already holds `lastReturnedPrev`. If the iterator held only the node to remove without knowing its predecessor, it would have to search from the head of the list to unlink that node, leading to O(n).

With an array, indexed access is fast and data is stored contiguously. However, removing at the front or middle must shift subsequent elements. With a linked list, moving between nodes requires following pointers; you cannot jump directly to the i-th element in constant time. In return, once a reference to the node and required links is available, detaching the node does not shift the entire dataset.

## 6. Using the Same Client for Both Structures

A client can write a function accepting `Iterable<E>` and traverse without knowing the concrete structure:

~~~java
static <E> void printAll(Iterable<E> values) {
    for (E value : values) {
        System.out.println(value);
    }
}
~~~

Either an array-backed collection or a linked list can be passed into this function. If the client needs to remove elements during traversal, the function can accept `Iterable<E>`, obtain `Iterator<E>`, and call `remove()` when the iterator's contract permits.

~~~java
static <E> void removeMatching(
        Iterable<E> values,
        java.util.function.Predicate<E> condition) {

    Iterator<E> iterator = values.iterator();

    while (iterator.hasNext()) {
        E value = iterator.next();

        if (condition.test(value)) {
            iterator.remove();
        }
    }
}
~~~

This function only works with iterators that support removal. If a read-only iterator is passed in, calling `remove()` throws `UnsupportedOperationException`. Thus, an API using this function should clearly document that the collection's iterator must support removal, or handle lack of support according to the application contract.

An alternative is to design the function as read-only without calling `remove()`. Then any suitable `Iterable<E>` can be traversed without committing to mutability.

## 7. Modifying the Collection and Multiple Iterators

Both array iterators and linked list iterators can adopt a fail-fast policy. The collection increments `modCount` on structural modifications; the iterator saves `expectedModCount` at creation and checks it before traversal operations.

If one iterator removes an element itself, it updates `expectedModCount` to continue operating. A second iterator on the same collection still holds the old version and may throw `ConcurrentModificationException` on its next operation.

Fail-fast is a best-effort error-detection mechanism, not a synchronization mechanism. It does not make the collection safe when multiple threads read and modify data concurrently. If concurrent access is needed, choose a collection with an appropriate concurrency contract, use a snapshot, or synchronize all operations under a consistent policy.

It is also important to distinguish structural modifications from value modifications. Replacing a value at a position without altering size or links is usually not a structural modification. The collection must consistently define which operations increment `modCount`.

## 8. Testing Iterators for Both Structures

When testing, focus on both the shared contract and structure-specific state.

| Case | Array | Linked list |
|---|---|---|
| Empty collection | `hasNext()` false; `next()` throws `NoSuchElementException` | Same |
| Remove first element | Shift remaining elements, cursor returns to index 0 | Update `head` |
| Remove middle element | Shift trailing elements, cursor steps back to removed index | Connect predecessor to successor |
| Remove last element | Decrement `size`; cursor equals new `size` | Update `tail` |
| Remove sole node | Array has `size` 0 | Both `head` and `tail` are `null` |
| Consecutive removals | Do not skip element shifted into removed slot | Do not skip `nextNode` after unlinking |
| External modification | Detect `modCount` mismatch if fail-fast | Same |

JUnit 5 example for the singly linked list:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class LinkedSequenceTest {
    @Test
    void emptyListHasNoNextElement() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        Iterator<Integer> iterator = values.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removesHeadAndContinuesAtNextNode() {
        LinkedSequence<String> values = new LinkedSequence<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals("B", iterator.next());
        assertEquals(1, values.size());
    }

    @Test
    void removesMiddleAndTail() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(1);
        values.add(2);
        values.add(3);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(1, iterator.next());
        assertEquals(2, iterator.next());
        iterator.remove();

        assertEquals(3, iterator.next());
        iterator.remove();

        assertFalse(iterator.hasNext());
        assertEquals(1, values.size());
    }

    @Test
    void removeOnlyNodeClearsHeadAndTail() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(7);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(7, iterator.next());
        iterator.remove();

        assertEquals(0, values.size());
        assertFalse(iterator.hasNext());

        values.add(9);
        assertEquals(9, values.iterator().next());
    }

    @Test
    void removeBeforeNextIsIllegal() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(1);

        assertThrows(
            IllegalStateException.class,
            values.iterator()::remove
        );
    }

    @Test
    void externalStructuralChangeIsDetected() {
        LinkedSequence<Integer> values = new LinkedSequence<>();
        values.add(1);
        values.add(2);

        Iterator<Integer> iterator = values.iterator();
        assertEquals(1, iterator.next());

        values.add(3);

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Tests covering head, middle, tail, and sole-node removal help catch bugs in updating `head`, `tail`, and predecessor references. Consecutive-removal tests confirm the iterator keeps `nextNode` accurate. If direct removal methods are added on the collection, test separately that existing iterators detect the structural modification.

## 9. Choosing a Data Structure Based on Usage

No single structure is best for every application. Base the choice on the most common operations:

- Choose a dynamic array when frequent indexed access, efficient sequential traversal, and appending at the end are needed, and the shift cost of front/middle removals is acceptable.
- Choose a linked list when insertions/removals at a position with a known node reference are needed and frequent random access is not required.
- For a singly linked list, store the predecessor in the iterator if O(1) removal of the traversed node is desired.
- For a doubly linked list, bidirectional links make detaching a known node O(1), at the trade-off of an extra reference per node and maintaining links in both directions.

Whether an array or a linked list is chosen, the client can still use the exact same Iterator protocol. This is the value of encapsulating the traversal strategy: the data structure dictates internal state and costs, while the client depends on a stable contract.

## 10. ConcreteIterator Design Checklist

Before finalizing an iterator, verify:

1. `next()` returns the correct next element and throws `NoSuchElementException` when exhausted.
2. `hasNext()` does not consume an element or alter removal state.
3. An array iterator updates its cursor after shifting elements.
4. A linked list iterator properly updates `head`, `tail`, predecessor, and `nextNode`.
5. `remove()` deletes only the most recently returned element and only once per successful `next()`.
6. `modCount` and `expectedModCount` are used consistently if fail-fast is applied.
7. Empty, single-element, head/middle/tail removal, consecutive removal, and external modification cases are tested.

The same Iterator protocol can hide the differences between an array and a linked list. A well-designed iterator keeps minimal yet sufficient state to execute the right traversal order and removal operation. When that state is tailored to the data structure, clients can traverse different collections in the exact same way.
