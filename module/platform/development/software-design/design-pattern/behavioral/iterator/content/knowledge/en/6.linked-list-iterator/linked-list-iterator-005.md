# Handling a Single-Node List and Transitioning to the Empty State

In the chapter **Implementing an Iterator for a Linked List** of module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, we examine an edge case that easily corrupts a data structure: a linked list with only one node. When the sole node is removed, the list must transition from a one-element state to an empty state. The iterator must also update its pointers properly so it does not return the deleted node or access an invalid link.

## 1. Three Fundamental States of a Singly Linked List

A singly linked list typically keeps a `head` reference to the first node, a `tail` reference to the last node, and a `size` variable counting the nodes. Each node holds a value and a `next` reference to the following node.

Three critical states:

| State | `head` | `tail` | `size` | Links |
|---|---|---|---:|---|
| Empty | `null` | `null` | 0 | No nodes. |
| Exactly one node | Both point to the sole node | Both point to the sole node | 1 | `head.next == null`. |
| Two or more nodes | Points to the first node | Points to the last node | Greater than 1 | `tail.next == null`. |

When the list has one node, `head` and `tail` are not two distinct nodes. Both reference the same object:

```text
head, tail
   |
   v
+--------+---------+
| value  | next    | ----> null
+--------+---------+

size = 1
```

After removing the sole node, the state must become:

```text
head ----> null
tail ----> null

size = 0
```

This is a key invariant: an empty list must have both `head` and `tail` equal to `null`, and `size` equal to 0. Setting only `head = null` while forgetting to update `tail` leaves behind a stale reference. The next insertion may link onto the old node or cause `head` and `tail` to no longer describe the same list.

## 2. Why Does the Single-Node Case Need Special Care?

In a multi-node list, removing the head usually only requires advancing `head` to the next node. However, if there is only one node, `head.next` is `null`; after `head = head.next`, the list is empty. In that case, `tail` must also be set to `null`.

Similarly, when removing the tail node, we normally shift `tail` back to the preceding node. If the removed node is also the head node, no preceding node exists; the result must again be an empty list.

Common mistakes:

- Removing the sole node while only updating `head`, leaving `tail` pointing to the deleted node.
- Decrementing `size` while forgetting to handle the two endpoints.
- Setting `tail = tail.next` when `tail.next` is `null`, without realizing `head` must also be updated.
- Inside the iterator, removing the last returned node while keeping the predecessor pointer pointing to the node detached from the list.
- Allowing `remove()` to be called twice for the same element or called before `next()`.

## 3. Removing the Head Node and Preserving Invariants

For a singly linked list, removing from the front of the list can be written as:

```java
public E removeFirst() {
    if (head == null) {
        throw new NoSuchElementException("List is empty");
    }

    Node<E> removed = head;
    head = head.next;
    size--;

    if (head == null) {
        // The removed node was the sole node.
        tail = null;
    }

    removed.next = null;
    return removed.value;
}
```

The condition `head == null` after advancing the front of the list indicates that the removed node was the last remaining one. In that case, `tail = null` must be set. Detaching `removed.next` from the list ensures the deleted node no longer holds a link to the remainder.

If the list initially had multiple nodes, after removing the head, `head` points to the second node and `tail` still points to the original last node. If it initially had only one node, both endpoints become `null`.

## 4. Iterator for a Singly Linked List

A linked list iterator does not need an array index. It holds a reference to the next node to be returned. For a forward traversal:

- `nextNode` is the node that the next call to `next()` will return.
- `next()` retrieves the value from `nextNode`, then advances `nextNode` to `nextNode.next`.
- `hasNext()` returns `true` when `nextNode` is non-`null`.
- Once past the last node, `nextNode` equals `null` and `hasNext()` returns `false`.

For a list with only one node, the iterator starts with `nextNode == head`. After one `next()` call, `nextNode` becomes `null`. Thus, `hasNext()` returns `false` even before the node is removed from the list. That is correct: the iterator has already read the only available element.

If the iterator supports `remove()`, it needs to detach the most recently returned node from the list and update the related references. This is the trickier part in a singly linked list because detaching a node requires knowing its predecessor.

## 5. Complete Implementation with `remove()` on the Iterator

The following example illustrates a singly linked list with `head`, `tail`, `size`, and an iterator supporting removal of the last returned element. The iterator additionally stores the node preceding `nextNode` and the node preceding the last returned element so it can relink the list upon removal.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SinglyLinkedList<E> implements Iterable<E> {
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
            // List is empty: the new node is both head and tail.
            head = node;
            tail = node;
        } else {
            tail.next = node;
            tail = node;
        }

        size++;
        modCount++;
    }

    public E removeFirst() {
        if (head == null) {
            throw new NoSuchElementException("List is empty");
        }

        Node<E> removed = head;
        head = head.next;
        size--;

        if (head == null) {
            tail = null;
        }

        removed.next = null;
        modCount++;
        return removed.value;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private Node<E> nextNode = head;
            private Node<E> previousNode;
            private Node<E> lastReturned;
            private Node<E> lastReturnedPrevious;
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

                lastReturnedPrevious = previousNode;
                lastReturned = nextNode;
                nextNode = nextNode.next;
                previousNode = lastReturned;
                return lastReturned.value;
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned == null) {
                    throw new IllegalStateException(
                        "Must call next() before remove()"
                    );
                }

                if (lastReturnedPrevious == null) {
                    // The last returned node is head.
                    head = nextNode;
                } else {
                    lastReturnedPrevious.next = nextNode;
                }

                if (tail == lastReturned) {
                    tail = lastReturnedPrevious;
                }

                size--;
                lastReturned.next = null;
                previousNode = lastReturnedPrevious;

                if (size == 0) {
                    // Ensure both endpoints represent an empty list.
                    head = null;
                    tail = null;
                }

                lastReturned = null;
                lastReturnedPrevious = null;
                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

`modCount` and `expectedModCount` in the example provide best-effort detection when the list undergoes structural modification outside the iterator. When the iterator itself calls `remove()`, it increments `modCount` and re-synchronizes `expectedModCount` to continue traversal. This mechanism is not a synchronization lock and does not make the class safe when multiple threads modify the list concurrently.

### Why Does the Iterator Need to Store the Predecessor Node?

With a singly linked list, each node only knows its next node. To detach `lastReturned`, we must redirect the link from its preceding node to `nextNode`:

```text
Before removing B:
head -> A -> B -> C -> null
             ^       ^
       lastReturned  nextNode
       lastReturnedPrevious = A

After removing B:
head -> A ------> C -> null
```

If `lastReturnedPrevious == null`, the removed node is `head`, so `head` shifts directly to `nextNode`. If the removed node is `tail`, `tail` must step back to `lastReturnedPrevious`. When the removed node is the sole node, both conditions occur together: both `head` and `tail` are set to `null`.

After removal, `previousNode` must also step back to the predecessor node. Keeping `previousNode` pointing to the just-detached node can cause a subsequent `remove()` or `next()` to use a predecessor that no longer belongs to the list.

## 6. Tracing State Transitions for the Sole Node

Suppose the list holds only the value `A`:

```text
head = tail = A
A.next = null
size = 1
```

A new iterator has `nextNode = A`. Upon calling `next()`:

1. `lastReturned` receives `A`.
2. `nextNode` receives `A.next`, which is `null`.
3. `hasNext()` returns `false` because no next node remains.
4. `remove()` detaches `A`; because `A` is both `head` and `tail`, both are updated to `null`.
5. `size` decreases from 1 to 0; `previousNode` also becomes `null`.

State after removal:

```text
head = null
tail = null
size = 0
nextNode = null
previousNode = null
lastReturned = null
```

At this point `hasNext()` returns `false`. Calling `next()` again throws `NoSuchElementException`. Calling `remove()` again without a successful `next()` throws `IllegalStateException`.

## 7. Elements Can Be Added After the List Becomes Empty

Another important check is confirming the list can be reused after its last remaining node is removed. When `head` and `tail` are both `null`, `addLast()` must recognize the empty list and assign both endpoints to the new node:

```java
SinglyLinkedList<String> names = new SinglyLinkedList<>();
names.addLast("An");

Iterator<String> iterator = names.iterator();
System.out.println(iterator.next()); // An
iterator.remove();

System.out.println(names.isEmpty()); // true
names.addLast("Bình");
System.out.println(names.size());   // 1

for (String name : names) {
    System.out.println(name);       // Bình
}
```

After adding again, `head` and `tail` both point to the node containing `Bình`, `size` is 1, and that node's `next` is `null`. If the old `tail` had not been reset to `null`, the first-node insertion branch might not execute properly.

## 8. Contract of `Iterator.remove()`

Under the Java `Iterator` contract, `remove()` deletes the element most recently returned by `next()`. This is an optional operation; the example above actively supports it. Key rules to remember:

- Do not call `remove()` before a successful `next()` call.
- After removing an element, do not call `remove()` again for the same element; a successful `next()` must happen first.
- If the iterator does not support removal, it may throw `UnsupportedOperationException`.
- Calling `next()` after elements are exhausted must throw `NoSuchElementException`.

In this example, `lastReturned == null` indicates either no valid element has been returned yet or the most recent element has already been removed. Thus, this check guards against both premature calls and repeated calls.

## 9. Testing Single-Node and Empty Cases

The following JUnit 5 tests focus on transitioning from one node to empty, re-adding capability, and `remove()` invocation rules:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SinglyLinkedListTest {
    @Test
    void removingOnlyNodeThroughIteratorMakesListEmpty() {
        SinglyLinkedList<String> names = new SinglyLinkedList<>();
        names.addLast("An");

        Iterator<String> iterator = names.iterator();
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());

        iterator.remove();

        assertTrue(names.isEmpty());
        assertEquals(0, names.size());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void listCanAcceptANewNodeAfterItsOnlyNodeWasRemoved() {
        SinglyLinkedList<String> names = new SinglyLinkedList<>();
        names.addLast("An");

        Iterator<String> iterator = names.iterator();
        assertEquals("An", iterator.next());
        iterator.remove();

        names.addLast("Bình");
        assertEquals(1, names.size());

        Iterator<String> nextIterator = names.iterator();
        assertEquals("Bình", nextIterator.next());
        assertFalse(nextIterator.hasNext());
    }

    @Test
    void removeFirstResetsBothEndsWhenThereIsOneNode() {
        SinglyLinkedList<Integer> numbers = new SinglyLinkedList<>();
        numbers.addLast(42);

        assertEquals(Integer.valueOf(42), numbers.removeFirst());
        assertTrue(numbers.isEmpty());
        assertEquals(0, numbers.size());

        numbers.addLast(99);
        assertEquals(Integer.valueOf(99), numbers.iterator().next());
    }

    @Test
    void removeRequiresANextCallAndCannotRepeatForSameElement() {
        SinglyLinkedList<String> names = new SinglyLinkedList<>();
        names.addLast("An");
        Iterator<String> iterator = names.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals("An", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }
}
```

The tests above verify:

- The iterator reads the sole node and recognizes that elements are exhausted.
- Removing the read node makes the list empty, `size` returns to 0, and the iterator has no next element.
- The list can accept a new node after becoming empty, proving `head` and `tail` were reset accurately.
- `remove()` follows the method-call sequence of `Iterator`.

Additional tests for lists with two or more nodes should be added to verify that removing head, middle, and tail nodes does not break links. In particular, when removing the tail node, `tail` must point to the predecessor node and `tail.next` must be `null`.

## 10. What to Check When Debugging

When the iterator or list fails on edge cases, check sequentially:

1. Was the list empty before the operation (`head == null`, `tail == null`, `size == 0`)?
2. If there is exactly one node, do `head == tail` and `head.next == null` hold?
3. After removing the head node, if `head` becomes `null`, was `tail` set to `null`?
4. After removing the tail node, did `tail` step back to the predecessor node?
5. Did `size` decrease exactly once per removed node?
6. Did the iterator advance `nextNode` before detaching the just-returned node?
7. After `remove()`, does `previousNode` point to the new predecessor of `nextNode`?
8. Was `lastReturned` reset to prevent repeated removal?
9. Does `next()` throw `NoSuchElementException` when `nextNode == null`?

## Key Takeaways

For a singly linked list with only one node, `head` and `tail` both point to that node. When removing the sole node, both `head` and `tail` must be set to `null`, and `size` reduced to 0. The iterator must update `nextNode`, the predecessor node, and the `lastReturned` state after removal. When invariants are properly preserved, the list can transition to empty, the iterator terminates cleanly, and the collection can still accept new elements afterward.
