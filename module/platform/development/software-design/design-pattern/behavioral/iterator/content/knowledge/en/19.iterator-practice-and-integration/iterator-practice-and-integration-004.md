# Completing a Linked List Iterator with Invariant Testing

In the **Iterator** design pattern, client code traverses elements sequentially without knowing the internal storage structure. To fully understand this contract, we will implement a singly linked list with `Iterable<E>` and a custom iterator. The iterator supports `hasNext()`, `next()`, and `remove()`, while detecting external structural modifications via a fail-fast mechanism.

This practice exercise focuses on two responsibilities: maintaining proper pointer state when removing elements during traversal and preserving the list's invariants after every operation. The tests will verify both traversal results and the structure of `head`, `tail`, element count, and links between nodes.

After this lesson, you will be able to:

- Design a singly linked list with `head`, `tail`, `size`, and `next` links.
- Implement `Iterable<E>` so the list can be used in a for-each loop.
- Implement an iterator capable of removing the most recently returned element without skipping the next one.
- Use `modCount` to detect structural changes not performed through the iterator.
- Write tests for list invariants, head/middle/tail removal, consecutive removals, and edge cases.

## 1. Defining List Invariants

We use a singly linked list. Each node holds a value and a reference to the next node. The list manages three fields:

- `head`: the first node, or `null` if the list is empty.
- `tail`: the last node, or `null` if the list is empty.
- `size`: the number of nodes currently in the list.

Every add or remove operation must preserve the following invariants:

1. `size` is non-negative.
2. The list is empty if and only if `head == null` and `tail == null`.
3. If the list is non-empty, both `head` and `tail` are non-null.
4. `tail.next == null`.
5. Following `next` links from `head` must visit exactly `size` nodes, and the last node must be `tail`.

For example, a list with three elements must look like:

```text
head                         tail
  |                            |
  v                            v
[A | next] -> [B | next] -> [C | null]
size = 3
```

When removing the first node, `head` must advance to the next node. When removing the last node, `tail` must move back to the preceding node. If removing the sole element, both `head` and `tail` must become `null` and `size` must equal `0`.

## 2. Why Does the Iterator Need to Track the Preceding Node?

In a singly linked list, to unlink a node from the chain, we must update the `next` link of the node preceding it. The iterator therefore needs to maintain a bit of state:

| Iterator Field | Meaning |
|---|---|
| `nextNode` | The node that the next call to `next()` will return |
| `nextPrev` | The node immediately preceding `nextNode` |
| `lastReturned` | The node most recently returned by `next()` |
| `lastReturnedPrev` | The node preceding `lastReturned` |
| `expectedModCount` | The structural version expected by the iterator |

When `next()` returns a node, the iterator remembers that node and its predecessor, then advances `nextNode` to the following node. When `remove()` is called, the iterator links the preceding node to the following node, adjusts `head` or `tail` if necessary, and updates pointer state.

After removing the just-returned node, `nextNode` remains the next node to traverse. If `nextPrev` points to the newly removed node, `nextPrev` must be moved back to its predecessor. This is the crucial detail that enables removing two consecutive elements without the iterator skipping any element.

## 3. Implementing the List and Iterator

The following code is a minimal implementation for practice. The list provides `addLast`, `size`, and `isEmpty`; the iterator provides `hasNext`, `next`, and `remove`. We omit index-based operations because they are unnecessary for sequential traversal.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SinglyLinkedList<E> implements Iterable<E> {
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

    public void addLast(E item) {
        Node<E> added = new Node<>(item);
        if (tail == null) {
            head = added;
        } else {
            tail.next = added;
        }
        tail = added;
        size++;
        modCount++;
    }

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    @Override
    public Iterator<E> iterator() {
        return new Itr();
    }

    private final class Itr implements Iterator<E> {
        private Node<E> nextNode = head;
        private Node<E> nextPrev;
        private Node<E> lastReturned;
        private Node<E> lastReturnedPrev;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (modCount != expectedModCount) {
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

            lastReturnedPrev = nextPrev;
            lastReturned = nextNode;
            nextPrev = nextNode;
            nextNode = nextNode.next;
            return lastReturned.item;
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned == null) {
                throw new IllegalStateException(
                    "next() must be called once before remove()"
                );
            }

            Node<E> successor = lastReturned.next;
            if (lastReturnedPrev == null) {
                head = successor;
            } else {
                lastReturnedPrev.next = successor;
            }

            if (tail == lastReturned) {
                tail = lastReturnedPrev;
            }

            size--;
            modCount++;
            expectedModCount++;

            if (nextPrev == lastReturned) {
                nextPrev = lastReturnedPrev;
            }

            lastReturned.next = null;
            lastReturned = null;
            lastReturnedPrev = null;
        }
    }

    // Test helper: do not traverse beyond size nodes to detect cycles.
    boolean invariantsHold() {
        if (size < 0) {
            return false;
        }
        if (size == 0) {
            return head == null && tail == null;
        }
        if (head == null || tail == null || tail.next != null) {
            return false;
        }

        int count = 0;
        Node<E> last = null;
        for (Node<E> current = head; current != null; current = current.next) {
            count++;
            if (count > size) {
                return false;
            }
            last = current;
        }
        return count == size && last == tail;
    }
}
```

`remove()` may only be called after a `next()` call that has not yet been consumed by another `remove()`. After removal, the iterator increments both `modCount` and `expectedModCount`: the list has changed, but that change was performed by the iterator itself, so the iterator remains valid. If `addLast()` is called externally while the iterator is active, the two counters no longer match and the next call to `hasNext()`, `next()`, or `remove()` will throw `ConcurrentModificationException`.

The `invariantsHold()` method is an `O(n)` test helper. In a real library, it can be kept package-private as in the example, or the checking logic can be moved into a test fixture to avoid putting diagnostic APIs into a production class.

## 4. Verifying How the Iterator Removes Elements

Consider the list `[1, 2, 3, 4]`:

1. `next()` returns `1`; `remove()` removes the first node, so `head` moves to `2`.
2. Two subsequent `next()` calls return `2` then `3`; `remove()` removes `3`, linking `2` directly to `4`.
3. `next()` returns `4`; `remove()` removes the last node, so `tail` must move back to node `2`.
4. Adding `5` afterward must link `5` after `2`, proving `tail` was updated properly.

Usage example:

```java
SinglyLinkedList<Integer> numbers = new SinglyLinkedList<>();
numbers.addLast(1);
numbers.addLast(2);
numbers.addLast(3);
numbers.addLast(4);

Iterator<Integer> it = numbers.iterator();
while (it.hasNext()) {
    int value = it.next();
    if (value % 2 == 0) {
        it.remove();
    }
}
// The list now contains [1, 3].
```

The loop removing even numbers demonstrates that the iterator can continue traversing after removal. After each removal, `nextNode` still points to the next unprocessed element.

## 5. Invariant Testing with JUnit 5

A good test should simultaneously verify:

- Elements are traversed in the right order.
- The list has the correct `size` and empty state.
- `head` and `tail` are updated properly after removals.
- Links do not form cycles and the number of nodes reachable from `head` equals `size`.
- The iterator adheres to its contract when `remove()` is called at an invalid time.
- External structural modifications are detected.

Test example placed in the same package as `SinglyLinkedList` to access `invariantsHold()`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SinglyLinkedListTest {
    private static <E> java.util.List<E> valuesOf(Iterable<E> source) {
        java.util.List<E> result = new ArrayList<>();
        for (E value : source) {
            result.add(value);
        }
        return result;
    }

    @Test
    void emptyAndSingleElementListsKeepTheirInvariants() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        Iterator<Integer> emptyIterator = list.iterator();

        assertTrue(list.isEmpty());
        assertEquals(0, list.size());
        assertFalse(emptyIterator.hasNext());
        assertThrows(NoSuchElementException.class, emptyIterator::next);
        assertTrue(list.invariantsHold());

        list.addLast(7);
        assertEquals(Arrays.asList(7), valuesOf(list));
        assertEquals(1, list.size());
        assertTrue(list.invariantsHold());
    }

    @Test
    void iteratorRemoveMaintainsHeadMiddleTailAndSize() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        for (int value = 1; value <= 4; value++) {
            list.addLast(value);
        }
        Iterator<Integer> it = list.iterator();

        assertEquals(1, it.next());
        it.remove(); // Remove head.
        assertEquals(Arrays.asList(2, 3, 4), valuesOf(list));
        assertEquals(3, list.size());
        assertTrue(list.invariantsHold());

        assertEquals(2, it.next());
        assertEquals(3, it.next());
        it.remove(); // Remove middle node.
        assertEquals(Arrays.asList(2, 4), valuesOf(list));
        assertEquals(2, list.size());
        assertTrue(list.invariantsHold());

        assertEquals(4, it.next());
        it.remove(); // Remove tail.
        assertEquals(Arrays.asList(2), valuesOf(list));
        assertEquals(1, list.size());
        assertFalse(it.hasNext());
        assertTrue(list.invariantsHold());

        list.addLast(5); // Verify new tail is linked properly.
        assertEquals(Arrays.asList(2, 5), valuesOf(list));
        assertTrue(list.invariantsHold());
    }

    @Test
    void consecutiveRemovalsDoNotSkipTheNextNode() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        for (int value : Arrays.asList(1, 2, 4, 5, 6)) {
            list.addLast(value);
        }

        Iterator<Integer> it = list.iterator();
        while (it.hasNext()) {
            if (it.next() % 2 == 0) {
                it.remove();
            }
            assertTrue(list.invariantsHold());
        }

        assertEquals(Arrays.asList(1, 5), valuesOf(list));
        assertEquals(2, list.size());
        assertTrue(list.invariantsHold());
    }

    @Test
    void removeRequiresOneUnremovedNextCall() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        list.addLast(10);
        Iterator<Integer> it = list.iterator();

        assertThrows(IllegalStateException.class, it::remove);
        assertEquals(10, it.next());
        it.remove();
        assertThrows(IllegalStateException.class, it::remove);
        assertTrue(list.isEmpty());
        assertTrue(list.invariantsHold());
    }

    @Test
    void externalStructuralChangeMakesIteratorFailFast() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        list.addLast(1);
        list.addLast(2);
        Iterator<Integer> it = list.iterator();

        assertEquals(1, it.next());
        list.addLast(3);
        assertThrows(ConcurrentModificationException.class, it::next);
        assertEquals(Arrays.asList(1, 2, 3), valuesOf(list));
        assertTrue(list.invariantsHold());
    }

    @Test
    void nullIsAValidElementAndIsNotConfusedWithEndOfIteration() {
        SinglyLinkedList<Integer> list = new SinglyLinkedList<>();
        list.addLast(null);
        list.addLast(2);
        Iterator<Integer> it = list.iterator();

        assertTrue(it.hasNext());
        assertNull(it.next());
        assertTrue(it.hasNext());
        assertEquals(2, it.next());
        assertFalse(it.hasNext());
        assertTrue(list.invariantsHold());
    }
}
```

The tests above cover empty lists, single-element lists, head/middle/tail removals, consecutive removals, invalid `remove()` calls, external modifications, and `null` elements. For a larger implementation, add tests for `clear`, direct head/tail removals, adding multiple elements after the list becomes empty, and randomized operation sequences checked against a reference `ArrayList`.

## 6. Why Test Invariants After Every Operation?

Comparing only the final list is not enough. For example, if `size` decrements properly but `tail` still points to the removed node, the current traversal may still yield the expected result. The bug only surfaces when adding the next element. Checking invariants immediately after removing `tail` catches the bug before it propagates to another operation.

Similarly, if we forget to update `nextPrev` when removing a middle node, the next removal may wire links incorrectly or drop a node. Consecutive removals are an important test for iterator state because they exercise the relationship among `nextNode`, `nextPrev`, and the node just removed.

A practical testing strategy is to assert invariants after each structural operation, then verify element order with an independent traversal. With randomized tests, you can apply the same sequence of `addLast` and iterator removals to both the custom list and a reference collection, comparing contents after each step.

## 7. Complexity and Limitations of Fail-Fast

With this implementation:

| Operation | Complexity |
|---|---:|
| `size()` and `isEmpty()` | `O(1)` |
| `addLast()` | `O(1)` by maintaining `tail` |
| Create iterator | `O(1)` |
| `hasNext()` and `next()` | `O(1)` per call |
| `remove()` after `next()` | `O(1)` because the iterator tracks the preceding node |
| Full list traversal | `O(n)` |
| `invariantsHold()` | `O(n)` |

The iterator only uses a fixed number of references, so auxiliary memory is `O(1)`. In return, the iterator only supports unidirectional traversal. If backward traversal or index inspection is required, consider a doubly linked list and `ListIterator`.

`modCount` and `expectedModCount` help detect certain structural modifications outside the iterator. The fail-fast mechanism is only best-effort: it does not lock the list, does not guarantee detection of all concurrent modifications, and does not make the structure thread-safe. When multiple threads access the list concurrently, a synchronization policy or an appropriate data structure is required.

## 8. Completing the Practice Exercise

Before considering a custom iterator complete, ask yourself:

1. When the list is empty, are `head`, `tail`, and `size` consistent?
2. When removing the head, middle, or tail node, are links and `tail` updated correctly?
3. After `next()` followed by `remove()`, does the iterator continue from the exact next node?
4. After the iterator performs a removal itself, is `expectedModCount` updated so the iterator stays valid?
5. When the collection is modified externally, does the iterator detect the version mismatch?
6. Do the tests verify invariants immediately after each structural operation?

Implementing `Iterable` and `Iterator` for a linked list demonstrates that an iterator is a concrete stateful contract. A correct implementation must maintain both traversal state and data structure state. Combining result assertions with invariant assertions catches link update bugs, wrong `size`, stale `tail`, and element-skipping bugs after removal early.
