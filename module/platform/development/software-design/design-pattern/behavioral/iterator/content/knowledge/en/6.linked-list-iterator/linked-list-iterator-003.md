# Tracking the Last Returned Node and Previous Node in a Singly Linked List

## Objectives

After this lesson, you will be able to:

- Explain why a singly linked list iterator needs to track the next node and the node preceding it.
- Distinguish between the node about to be returned, the node just returned, and the node preceding the just-returned node.
- Implement `Iterator<E>` for a singly linked list without exposing the `Node<E>` class.
- Implement `remove()` per its contract by relinking nodes and updating `head`, `tail`, and `size`.
- Analyze deletion cases at the head, middle, and tail of the list and test iterator state after each operation.

## Why Does a Singly Linked List Need to Track the Previous Node?

In an array or `ArrayList`, an iterator usually represents its traversal position with an index. When removing the last returned element, the array structure can shift subsequent elements to fill the gap.

A singly linked list has no index, and each node only knows its next node. A node has the form:

~~~text
+---------+---------+
|  value  |  next   | ----> next node
+---------+---------+
~~~

To remove a node from the chain, we must change the link of the node preceding it. If the list is currently:

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
          ^
      to be removed
~~~

We must change `A.next` to point to `C`:

~~~text
head
 |
 v
[A] ----------------> [C] ---> null

          [B] (detached from chain)
~~~

If the iterator only holds node `B` that was just returned without knowing the preceding node, it cannot update the link from `A` in constant time. It would have to walk from `head` to find the node before `B`, making removal cost O(n).

Therefore, when implementing an iterator for a singly linked list with efficient `remove()` support, we need to store an additional reference to the previous node. This state belongs to each individual iterator, not to a shared traversal pointer on the collection.

## Distinguishing References Inside the Iterator

An understandable design distinguishes four references:

| State name | Meaning |
|---|---|
| `nextNode` | The node that the next call to `next()` will return. |
| `nextPrev` | The node immediately preceding `nextNode`; `null` if `nextNode` is currently the head node. |
| `lastReturned` | The node returned by the most recent successful call to `next()`. |
| `lastReturnedPrev` | The node immediately preceding `lastReturned` at the time that node was returned. |

These two pairs of references serve different roles:

- `nextNode` and `nextPrev` describe the upcoming traversal position.
- `lastReturned` and `lastReturnedPrev` describe the element that `remove()` is permitted to remove.

After a successful `next()` call, `lastReturned` is the node just returned. `nextNode` moves to the subsequent node, while `nextPrev` becomes the node just returned. Before updating those references, the iterator must save the old `nextPrev` into `lastReturnedPrev`.

## Tracing State Through a Traversal

Suppose the initial list has three nodes A, B, and C:

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
~~~

When the iterator is first created:

| State | Value |
|---|---|
| nextNode | A |
| nextPrev | null |
| lastReturned | null |
| lastReturnedPrev | null |

No element has been returned yet, so there is no valid node to remove.

### After the First next()

The iterator returns A. Before advancing to B, it records that the node preceding A is `null`.

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
 ^       ^
 |       |
last     nextNode
Returned
~~~

| State | Value |
|---|---|
| nextNode | B |
| nextPrev | A |
| lastReturned | A |
| lastReturnedPrev | null |

If `remove()` is called now, A is the head node. The iterator updates `head = A.next` so B becomes the new head node.

### After the Second next()

The iterator returns B. The node preceding B is A, so it stores A in `lastReturnedPrev`.

~~~text
head
 |
 v
[A] ---> [B] ---> [C] ---> null
          ^       ^
          |       |
      lastReturned nextNode
~~~

| State | Value |
|---|---|
| nextNode | C |
| nextPrev | B |
| lastReturned | B |
| lastReturnedPrev | A |

If `remove()` is called, the iterator uses A to bypass B: `A.next = C`. After removal, `nextPrev` must revert to A because A is now the node preceding C.

~~~text
head
 |
 v
[A] ----------------> [C] ---> null
          [B] (removed)
~~~

### After the Third next()

The iterator returns C. At that point `lastReturnedPrev` is A if B was removed, or B if it was not. If C is removed, the iterator must update `tail` to the node preceding C.

This case demonstrates that `lastReturnedPrev` cannot be deduced from `lastReturned.next`. It must be the reference recorded at the exact moment the node was returned.

## Implementing the Singly Linked List and Iterator

The following example builds `LinkedSequence<E>` with append and traversal operations. Both `Node<E>` and the concrete iterator are private details. Client code only receives `Iterator<E>` and values of type E.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LinkedSequence<E> implements Iterable<E> {

    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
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

    public void addLast(E value) {
        Node<E> node = new Node<>(value);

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
        private Node<E> nextPrev;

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

            Node<E> returned = nextNode;

            lastReturnedPrev = nextPrev;
            lastReturned = returned;

            nextNode = returned.next;
            nextPrev = returned;

            return returned.value;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned == null) {
                throw new IllegalStateException(
                    "Must call next() successfully before remove()"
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

            // The next node now follows lastReturnedPrev.
            nextPrev = lastReturnedPrev;

            // Detach the removed node from the chain.
            lastReturned.next = null;

            // Invalidate remove() until the next next() call.
            lastReturned = null;
            lastReturnedPrev = null;

            expectedModCount = modCount;
        }
    }
}
~~~

### Why Is Every Step in next() Needed?

The core of `next()` is:

~~~java
Node<E> returned = nextNode;

lastReturnedPrev = nextPrev;
lastReturned = returned;

nextNode = returned.next;
nextPrev = returned;

return returned.value;
~~~

This order guarantees:

1. `returned` holds the node about to be returned before pointers change.
2. `lastReturnedPrev` records the node before the returned node.
3. `lastReturned` records the exact node just returned.
4. `nextNode` advances to the next node.
5. `nextPrev` becomes the node just returned, because it now precedes `nextNode`.

If you assign `nextPrev = returned` before saving `lastReturnedPrev`, the iterator loses the reference to the node preceding the just-returned element. Then `remove()` might link the wrong node or have to traverse again from the start.

### Why Must remove() Adjust nextPrev?

Suppose the iterator just returned B in the chain A → B → C:

- `lastReturnedPrev = A`
- `lastReturned = B`
- `nextNode = C`
- `nextPrev = B`

When removing B, the iterator sets `A.next = C`. The node preceding C is now A, no longer B. Thus we must update:

~~~java
nextPrev = lastReturnedPrev;
~~~

If this step is forgotten, the next call to `next()` may record `lastReturnedPrev = B` even though B was detached from the list. A subsequent `remove()` will operate on a node no longer belonging to the collection and can corrupt the links.

## Removing from Head, Middle, and Tail

The same algorithm handles all three positions, though the conditions for updating `head` and `tail` differ.

| Position of returned node | Condition | Link update |
|---|---|---|
| Head of list | `lastReturnedPrev == null` | `head = lastReturned.next` |
| Middle | Has predecessor and `lastReturned != tail` | `lastReturnedPrev.next = lastReturned.next` |
| Tail of list | `lastReturned == tail` | `tail = lastReturnedPrev` |
| Sole node | Returned node is both head and tail | Both `head` and `tail` become `null` |

After every valid removal:

- `size` decreases by exactly one.
- `modCount` increments so other iterators detect that the collection changed.
- `nextNode` still points to the next unreturned element.
- `nextPrev` becomes the node preceding `nextNode` after links are reconnected.
- `lastReturned` and `lastReturnedPrev` are reset so repeated removal is disallowed.

Example of removing the head node:

~~~text
Before:
head
 |
 v
[A] ---> [B] ---> [C] ---> null

Iterator has returned A:
lastReturned = A
lastReturnedPrev = null
nextNode = B

After remove():
head
 |
 v
[B] ---> [C] ---> null
~~~

Example of removing the tail node:

~~~text
Before:
head
 |
 v
[A] ---> [B] ---> [C] ---> null

Iterator has returned C:
lastReturned = C
lastReturnedPrev = B
nextNode = null

After remove():
head
 |
 v
[A] ---> [B] ---> null
        ^
       tail
~~~

If the list has only one node, `lastReturnedPrev` is `null` and `lastReturned` is also `tail`. Both update conditions cause both `head` and `tail` to become `null`, and `size` drops to 0.

## The remove() Contract and Valid State

According to the `Iterator<E>` contract, `remove()` removes from the underlying collection the last element returned by the most recent successful `next()` call, if the iterator supports removal.

Rules to follow:

- Calling `remove()` before the first successful `next()` must throw `IllegalStateException`.
- After a successful `next()`, `remove()` may be called once.
- Calling `remove()` a second time without an intervening `next()` must throw `IllegalStateException`.
- If the iterator does not support removal, it may throw `UnsupportedOperationException`.
- After removing via the iterator, the iterator state must remain valid and traversal must not skip the next node.

Example:

~~~java
Iterator<String> iterator = sequence.iterator();

iterator.remove(); // IllegalStateException

String first = iterator.next();
iterator.remove(); // Valid if iterator supports remove()

iterator.remove(); // IllegalStateException
~~~

In the `LinkedSequence` example, the iterator supports removal, so it updates both links and traversal state. A read-only collection can intentionally throw `UnsupportedOperationException`; what matters is that this behavior is consistent with the API contract.

## Modifying the Collection Outside the Iterator

The example's iterator records `expectedModCount` when created. Each structural addition or removal via the collection increments `modCount`. If other code modifies the list while an iterator is active, the next call to `hasNext()`, `next()`, or `remove()` can detect the mismatch and throw `ConcurrentModificationException`.

~~~java
LinkedSequence<String> sequence = new LinkedSequence<>();
sequence.addLast("A");
sequence.addLast("B");

Iterator<String> iterator = sequence.iterator();

sequence.addLast("C");

iterator.next(); // ConcurrentModificationException
~~~

The fail-fast mechanism is best-effort. It helps catch certain programming mistakes, but does not guarantee detection of all concurrent changes, is not a synchronization mechanism, and does not make the collection thread-safe.

If multiple threads need to access the same list, choose a policy matching the consistency requirements: synchronized access, snapshot, or a concurrent collection whose iterator is designed for concurrent updates. Do not rely on an unsynchronized `modCount` to coordinate threads.

## Why Can't We Store Only lastReturned?

If the iterator only had:

~~~java
private Node<E> lastReturned;
~~~

then it would know the node to remove, but not which node needs to be relinked. In a singly linked list, each node only has a `next` reference, not a `prev` reference.

There are two approaches:

1. **Traverse again from head:** find the node whose `next` equals `lastReturned` and bypass that node. This avoids storing the previous node, but each `remove()` can cost O(n).
2. **Store the previous node in the iterator:** record `lastReturnedPrev` when `next()` returns an element. During `remove()`, relink immediately using the saved reference, making removal O(1).

The second approach requires a fixed number of extra references per iterator—that is, O(1) auxiliary space. It is the right choice when a collection wants to support iterator-based removal with constant cost.

If the structure is a doubly linked list, each node additionally has `prev`. The iterator can then use the backward link to find the previous node. However, a singly linked list typically saves memory per node; keeping the predecessor in the iterator is a trade-off between storage cost and traversal cost.

## Testing Critical State Transitions

Checking only the order of output elements is insufficient. A singly linked list iterator must also be tested for predecessor state, post-removal links, `head`, `tail`, and `size`.

The following JUnit 5 example tests behavior through the public API:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class LinkedSequenceTest {

    private List<String> values(LinkedSequence<String> sequence) {
        List<String> result = new ArrayList<>();
        for (String value : sequence) {
            result.add(value);
        }
        return result;
    }

    @Test
    void iteratorReturnsElementsInOrder() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");
        sequence.addLast("C");

        Iterator<String> iterator = sequence.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeHeadKeepsTheFollowingNode() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");
        sequence.addLast("C");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(List.of("B", "C"), values(sequence));
        assertEquals(2, sequence.size());
    }

    @Test
    void removeMiddleReconnectsPreviousToNext() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");
        sequence.addLast("C");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(List.of("A", "C"), values(sequence));
    }

    @Test
    void removeTailUpdatesTailForLaterAppend() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        sequence.addLast("C");

        assertEquals(List.of("A", "C"), values(sequence));
    }

    @Test
    void removeOnlyNodeMakesSequenceEmpty() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");

        Iterator<String> iterator = sequence.iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertTrue(sequence.isEmpty());
        assertEquals(0, sequence.size());
        assertFalse(sequence.iterator().hasNext());
    }

    @Test
    void removeRequiresANewSuccessfulNext() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");

        Iterator<String> iterator = sequence.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void iteratorDetectsExternalStructuralChange() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");

        Iterator<String> iterator = sequence.iterator();
        sequence.addLast("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void twoIteratorsHaveIndependentPositions() {
        LinkedSequence<String> sequence = new LinkedSequence<>();
        sequence.addLast("A");
        sequence.addLast("B");

        Iterator<String> first = sequence.iterator();
        Iterator<String> second = sequence.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
    }
}
~~~

The cases above verify:

1. Traversal in the exact link order.
2. Removing the head node without losing the rest.
3. Removing a middle node and connecting predecessor to successor.
4. Removing the tail node, updating `tail` so later appends remain valid.
5. Removing the sole node returns the collection to an empty state.
6. Cannot remove without a new successful `next()`.
7. Detecting external structural changes per the example's fail-fast policy.
8. Two iterators do not share positional state.

When adding further tests, remember to test calling `hasNext()` multiple times before `next()`, traversing an empty list, a list with a `null` element, and removing multiple nodes consecutively with the same iterator. For a `null` element, the iterator must return `null` as a valid value; only when `nextNode` is `null` does it mean there are no more nodes.

## Review Checklist for Custom Implementation

Before finalizing an iterator for a singly linked list, verify each item in order:

1. `nextNode` always points to the node to be returned next.
2. `nextPrev` is always the predecessor of `nextNode`, or `null` if `nextNode` is `head`.
3. `lastReturned` is assigned only after a successful `next()`.
4. `lastReturnedPrev` is captured from `nextPrev` before `nextPrev` advances.
5. `remove()` relinks via `lastReturnedPrev` without exposing `Node` externally.
6. When removing `head` or `tail`, the `head` and `tail` references are updated accurately.
7. After removal, `nextPrev` is reset to `lastReturnedPrev`.
8. `lastReturned` and `lastReturnedPrev` are invalidated to prevent repeated removal.
9. `size`, `modCount`, and `expectedModCount` are updated according to the chosen policy.
10. Each new iterator has independent state.

A good singly linked list iterator knows both the node about to be returned and the node preceding it. When these two references are updated in the right order, the iterator can traverse sequentially and remove the last returned element without exposing the `Node` structure or searching for the predecessor from the start.
