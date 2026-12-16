# Updating Links and Preserving Head, Tail, and Size Invariants

When implementing an Iterator for a singly linked list yourself, traversing elements is only part of the design. Insertion and removal operations must also accurately update the links and the three structural descriptors: **head** (front of the list), **tail** (end of the list), and **size** (element count). If any of these becomes inconsistent, the Iterator may stop too early, skip elements, walk into an invalid structure, or lose the ability to append at the end.

A singly linked list consists of nodes. Each node holds data and a reference to the next node. The list holds references to the first node, the last node, and the current node count. The Iterator holds a separate reference to the next node to return, allowing the Client to traverse sequentially without knowing how nodes are connected.

## Structure and Invariants to Preserve

A singly linked list node has two parts:

- **item**: the value stored in the node.
- **next**: reference to the next node; for the last node, `next` is `null`.

The list maintains three fields:

- **head**: reference to the first node.
- **tail**: reference to the last node.
- **size**: number of nodes reachable from `head`.

These fields must satisfy the following invariants after every public operation:

| Condition | Meaning |
| --- | --- |
| **size == 0** if and only if **head == null** and **tail == null** | An empty list has neither a head nor a tail node. |
| **size > 0** implies **head != null** and **tail != null** | A non-empty list must have both a head and a tail. |
| **tail.next == null** | The last node points to no other node. |
| Walking from **head** via **next** links visits exactly **size** nodes | The `size` counter matches the actual structure. |
| The last node reachable from **head** is **tail** | The `tail` reference always points to the end of the chain. |

Basic states can be visualized as:

~~~text
Empty list:
head = null
tail = null
size = 0

Three-element list:
head                         tail
  |                            |
  v                            v
[A | next] -> [B | next] -> [C | null]
size = 3
~~~

Do not treat `head`, `tail`, and `size` as three values that can be updated independently. Together they describe a single structure. Every operation modifying the node chain must update all related fields as one consistent step.

## Adding an Element at the Head

When prepending a node, the new node must point to the old `head`, and then `head` moves to the new node:

~~~text
Before:
head -> [A] -> [B] -> null
tail ---------> [B]
size = 2

Create node X:
[X] -> [A] -> [B] -> null
 ^
 new head

After:
head -> [X] -> [A] -> [B] -> null
tail ----------------------> [B]
size = 3
~~~

An initially empty list requires special handling. In that case, the new node is both the head node and the tail node. Updating only `head` while forgetting `tail` can cause a subsequent append at the end to access a `null` `tail` or lose links.

The update order matters: create the new node with `next` pointing to the current `head`, assign `head` to the new node, and if `tail` is `null`, set `tail` equal to `head`. Finally, increment `size`.

## Adding an Element at the Tail

When appending at the end, `tail` allows linking the new node in O(1) time without traversing from `head`:

~~~text
Before:
head -> [A] -> [B] -> null
tail ---------> [B]
size = 2

Create node C:
[C] -> null

Link tail.next = C, then tail = C:
head -> [A] -> [B] -> [C] -> null
tail ---------------------> [C]
size = 3
~~~

If the list is empty, `tail.next` cannot be assigned because `tail` is `null`. In that case, both `head` and `tail` receive the new node. For a non-empty list, link `tail.next` first and only then update `tail`. Incrementing `size` while forgetting to link the node or update `tail` leaves `size` out of sync with the number of nodes reachable from `head`.

## Removing the First Element and Clearing the List

Removing from the front is straightforward for a singly linked list: save the data at `head`, advance `head` to `head.next`, and decrement `size`.

~~~text
Before:
head -> [A] -> [B] -> [C] -> null
tail ---------------------> [C]
size = 3

After removing A:
head ------> [B] -> [C] -> null
tail -----------------> [C]
size = 2
~~~

If the list had only one node, after advancing `head` to `head.next`, `head` becomes `null`. In that case `tail` must also be set to `null`. Otherwise, the list has `size` equal to 0 while `tail` still points to the old node; a later append could attach onto a structure no longer belonging to the list.

The `clear` operation must also simultaneously set both `head` and `tail` to `null` and `size` to 0. If the list was already empty, `clear` does not need to change `modCount`; if it contained elements, this is a structural modification and should be recorded so existing Iterators can detect it.

## Implementing LinkedSequence<E>

The example below implements a generic singly linked list. The list supports adding to the front, adding to the back, removing the front, clearing all elements, and traversing via `Iterable`. The implementation verifies invariants with Java assertions to help catch bugs when run with the **-ea** flag.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class LinkedSequence<E> implements Iterable<E> {
    private static final class Node<E> {
        final E item;
        Node<E> next;

        Node(E item) {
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

    public void addFirst(E item) {
        Node<E> node = new Node<>(item);
        node.next = head;
        head = node;

        if (tail == null) {
            tail = node;
        }

        size++;
        modCount++;
        assert representationIsValid();
    }

    public void addLast(E item) {
        Node<E> node = new Node<>(item);

        if (tail == null) {
            // Empty list: new node is both head and tail.
            head = node;
            tail = node;
        } else {
            tail.next = node;
            tail = node;
        }

        size++;
        modCount++;
        assert representationIsValid();
    }

    public E removeFirst() {
        if (head == null) {
            throw new NoSuchElementException("List is empty");
        }

        E value = head.item;
        head = head.next;
        size--;

        if (head == null) {
            // The removed node was the last remaining one.
            tail = null;
        }

        modCount++;
        assert representationIsValid();
        return value;
    }

    public void clear() {
        if (size == 0) {
            return;
        }

        head = null;
        tail = null;
        size = 0;
        modCount++;
        assert representationIsValid();
    }

    private boolean representationIsValid() {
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
        Node<E> current = head;
        Node<E> last = null;
        while (current != null) {
            count++;
            if (count > size) {
                return false; // Detected a cycle or wrong size.
            }
            last = current;
            current = current.next;
        }
        return count == size && last == tail;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private Node<E> nextNode = head;
            private Node<E> previousToNext;
            private Node<E> lastReturned;
            private Node<E> predecessorOfLastReturned;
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

                predecessorOfLastReturned = previousToNext;
                lastReturned = nextNode;
                nextNode = nextNode.next;
                previousToNext = lastReturned;
                return lastReturned.item;
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned == null) {
                    throw new IllegalStateException(
                        "Call next() before remove()");
                }

                if (predecessorOfLastReturned == null) {
                    head = lastReturned.next;
                } else {
                    predecessorOfLastReturned.next = lastReturned.next;
                }

                if (tail == lastReturned) {
                    tail = predecessorOfLastReturned;
                }

                size--;
                previousToNext = predecessorOfLastReturned;
                lastReturned = null;
                predecessorOfLastReturned = null;

                if (head == null) {
                    tail = null;
                }

                modCount++;
                expectedModCount = modCount;
                assert representationIsValid();
            }
        };
    }
}

public final class LinkedSequenceDemo {
    public static void main(String[] args) {
        LinkedSequence<String> tasks = new LinkedSequence<>();
        tasks.addLast("Design");
        tasks.addLast("Implement");
        tasks.addFirst("Plan");

        Iterator<String> iterator = tasks.iterator();
        while (iterator.hasNext()) {
            String task = iterator.next();
            if (task.equals("Implement")) {
                iterator.remove();
            }
        }

        for (String task : tasks) {
            System.out.println(task);
        }
        System.out.println("size = " + tasks.size());
    }
}
~~~

This example shows that a linked list Iterator does not need an array index. **nextNode** points directly to the next node. After each successful `next`, the Iterator saves the just-returned node and advances `nextNode` along the `next` link. Two Iterators created from the same list have separate `nextNode` variables, so they can traverse independently.

## Why Does the Iterator Need to Store the Preceding Node?

In a singly linked list, a node only knows its next node. When the Iterator supports **remove()**, it needs to relink around the just-returned node. If the node to remove is `head`, simply advancing `head` to the next node suffices. If it lies in the middle or at the end of the list, the `next` link of the preceding node must be updated:

~~~text
Before removing B:
head -> [A] -> [B] -> [C] -> null
                 ^
            lastReturned
          predecessor = A

After removing B:
head -> [A] --------> [C] -> null
tail ----------------> [C]
~~~

Therefore, the Iterator stores **predecessorOfLastReturned**, the node preceding the just-returned element. It also stores **previousToNext**, the node preceding the current `nextNode`. After a successful removal, `previousToNext` must revert to `predecessorOfLastReturned` because `nextNode` is still the node immediately following the removed node.

When the removed node is `tail`, `tail` must step back to the preceding node. If the removed node is the sole node, both `head` and `tail` must become `null`. After removal, `lastReturned` is set to `null` so a consecutive `remove` is rejected with `IllegalStateException`. A subsequent successful `next` re-establishes permission to remove.

This is why removal in a singly linked list requires tracking more than a single reference. With a doubly linked list, nodes can point backward to the previous node, but the structure must store an extra link and maintain the corresponding `prev`/`next` invariants.

## Fail-Fast When the List Is Modified Outside the Iterator

In the example, **modCount** increments after every structural add, remove, or clear operation. The Iterator captures **expectedModCount** upon creation. `hasNext`, `next`, and `remove` check these two values. When the Iterator removes a node itself, it updates `expectedModCount` to the new `modCount` to continue traversing.

If a Client calls **addFirst**, **addLast**, **removeFirst**, or **clear** directly while an Iterator is active, the next operation on the Iterator throws `ConcurrentModificationException`. For example:

~~~java
Iterator<String> iterator = tasks.iterator();
tasks.addLast("Review");

iterator.hasNext(); // ConcurrentModificationException
~~~

Fail-fast is a common usage-error detection mechanism, not thread synchronization. `modCount` is not protected by a lock and is not guaranteed to detect every concurrent modification. If the list needs to be shared across multiple threads, proper synchronization or a suitable concurrent data structure must be chosen.

## Edge Cases to Verify

| Case | Desired state |
| --- | --- |
| Initialize empty list | `head` and `tail` are `null`, `size` equals 0; Iterator has no elements. |
| Add first element via `addFirst` | `head` and `tail` both point to the new node, `size` equals 1. |
| Add first element via `addLast` | `head` and `tail` both point to the new node, `size` equals 1. |
| Add to non-empty list | `tail.next` points to the new node; `tail` updates; `size` increments by one. |
| Remove sole element via `removeFirst` | Both `head` and `tail` are `null`; `size` equals 0. |
| Remove head when multiple elements exist | `head` shifts to the next node; `tail` stays unchanged; `size` decrements by one. |
| Remove tail via `Iterator.remove` | Previous node becomes `tail` and `tail.next` is `null`. |
| Remove head via `Iterator.remove` | `head` shifts to the next node; if list becomes empty, `tail` is also `null`. |
| Remove twice consecutively via the same Iterator | Second call throws `IllegalStateException`. |
| Traverse after Iterator self-removal | Next element is not skipped; `size` and links remain valid. |
| Modify list outside Iterator | Fail-fast Iterator detects it on the next operation. |
| Call `next` after exhaustion | Throws `NoSuchElementException`. |

A useful verification after any sequence of operations is to compare `size` with the number of nodes reachable from `head`, confirm the last node is `tail`, and verify `tail.next` is `null`. Pay special attention to transitions between an empty list and a single-element list, as those two cases most easily cause `head`, `tail`, and `size` to drift out of sync.

## Invariant Maintenance Checklist

- When adding at the front, link the new node to the old `head`; if the list was previously empty, update `tail`.
- When adding at the end, link `tail.next` and then update `tail`; if the list was empty, update both `head` and `tail`.
- When removing from the front, update `head`; if the new `head` is `null`, set `tail` to `null`.
- When clearing, set both `head` and `tail` to `null` and `size` to 0.
- After every structural change, update `size` once and record `modCount`.
- Each Iterator maintains its own traversal state, starting from `head` at creation time.
- If the Iterator supports `remove`, update the preceding node's link, `head`/`tail`, and `size`; then invalidate `lastReturned`.

When invariants are preserved after every operation, the Iterator can follow the chain of links and return the exact elements. The Client only needs to use `Iterable` or `Iterator`; details of `Node`, `head`, `tail`, and `next` wiring remain encapsulated inside the collection.
