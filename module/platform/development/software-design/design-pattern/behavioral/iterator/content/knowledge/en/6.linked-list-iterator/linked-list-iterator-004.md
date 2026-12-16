# Implementing remove() When the Element Is at the Head, Middle, or Tail

## Lesson Objectives

When implementing an iterator for a linked list yourself, the **remove()** method must delete the exact element returned by the most recent **next()** call. Removing a node at the head, middle, or tail of the list requires updating the links and list state consistently.

The Iterator pattern lets client code traverse elements sequentially without knowing the internal storage structure. For a singly linked list, the iterator can hold the next node, the node preceding the next node, and the last returned node. These references enable the iterator to remove the node in place without traversing again from the head.

After this lesson, you will be able to:

- Explain the contract of **Iterator.remove()**.
- Update links when removing the head node, a middle node, and the tail node.
- Properly maintain **head**, **tail**, **size**, and the structural modification counter.
- Prevent calling **remove()** before **next()** or calling it repeatedly for the same element.
- Keep the iterator continuing to traverse accurately after removing an element.
- Test empty collections, single-node lists, boundary positions, and external modifications.

Examples use Java 11 or later. Tests use JUnit 5.

## 1. Contract of Iterator.remove()

Per the **Iterator<E>** contract, **remove()** deletes from the underlying collection the last element returned by the iterator via **next()**. This method is an optional operation; an iterator that does not support removal may throw **UnsupportedOperationException**.

If the iterator supports removal, it must satisfy the following conditions:

1. **next()** must be called before **remove()**.
2. **remove()** may be called only once per call to **next()**.
3. After removal, the iterator must continue from the next element in traversal order.
4. If the collection is structurally modified from outside the iterator in an unsupported way, the iterator may detect it and throw **ConcurrentModificationException**.
5. If the preconditions for calling **remove()** are invalid, the method throws **IllegalStateException**.

Valid example:

~~~java
Iterator<String> iterator = names.iterator();

String first = iterator.next();
iterator.remove();

String second = iterator.next();
~~~

After removing the first element, the iterator can still return the next element. The caller does not need to manually adjust indices or relocate the position.

The following two situations must be rejected:

~~~java
Iterator<String> iterator = names.iterator();

// next() has not been called yet:
iterator.remove();
~~~

~~~java
Iterator<String> iterator = names.iterator();

iterator.next();
iterator.remove();

// next() has not been called again:
iterator.remove();
~~~

Both violate the valid state for removal and must throw **IllegalStateException** if the iterator supports **remove()**.

## 2. Singly Linked List Model

A singly linked list consists of nodes. Each node holds data and a reference to the next node:

~~~java
private static final class Node<E> {
    E item;
    Node<E> next;

    Node(E item) {
        this.item = item;
    }
}
~~~

The list typically manages three fields:

- **head**: the first node.
- **tail**: the last node, with **next == null**.
- **size**: the number of nodes currently in the list.

Example of a list with three elements:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null
                 ^
                 |
                tail
~~~

To remove a node in a singly linked list, we need to know the node preceding it. If the node to remove is **current**, the relinking step is:

~~~java
previous.next = current.next;
~~~

If **current** is the head node, there is no preceding node; instead, **head** must be updated. If **current** is the tail node, **tail** must be updated to the preceding node.

When using an iterator, we can store the previous node and current node during traversal so we do not have to find the previous node again with another pass.

## 3. State to Maintain in the Iterator

For a singly linked list, an iterator supporting removal can hold four references:

| Field | Meaning |
|---|---|
| **nextNode** | The node that the next call to **next()** will return |
| **nextNodePrev** | The node preceding **nextNode**, or **null** if nextNode is head |
| **lastReturned** | The node returned by the most recent call to **next()** |
| **lastReturnedPrev** | The node preceding **lastReturned**, or **null** if lastReturned is head |

Additionally, the iterator stores **expectedModCount** to detect structural modifications from outside.

Initial state:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null
 ^
 |
nextNode

nextNodePrev = null
lastReturned = null
lastReturnedPrev = null
~~~

On the first call to **next()**:

- **lastReturnedPrev** receives the value of **nextNodePrev**.
- **lastReturned** receives node A.
- **nextNodePrev** moves to node A.
- **nextNode** moves to node B.
- Value A is returned.

State after calling **next()**:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null
        ^
        |
      nextNode

lastReturned = A
lastReturnedPrev = null
nextNodePrev = A
~~~

If the caller invokes **remove()** right now, the iterator knows A is the head node because **lastReturnedPrev == null**. After removing A, **head** moves to B and **nextNodePrev** reverts to **null**. The iterator continues at B.

Holding both the previous node and the next node is the key to deleting the last returned node without losing the traversal position.

## 4. Implementing the List and an Iterator Supporting remove()

The example below implements a minimal singly linked list. The **addLast()** method appends a node at the end; the iterator supports **remove()** and detects external structural modifications.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SinglyLinkedList<E> implements Iterable<E> {

    private static final class Node<E> {
        E item;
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

    public void addLast(E item) {
        Node<E> node = new Node<>(item);

        if (tail == null) {
            head = node;
            tail = node;
        } else {
            tail.next = node;
            tail = node;
        }

        size++;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new ListItr();
    }

    private final class ListItr implements Iterator<E> {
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

            nextNodePrev = nextNode;
            nextNode = nextNode.next;

            return lastReturned.item;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned == null) {
                throw new IllegalStateException(
                        "Must call next() before remove()"
                );
            }

            if (lastReturnedPrev == null) {
                head = nextNode;
            } else {
                lastReturnedPrev.next = nextNode;
            }

            if (lastReturned == tail) {
                tail = lastReturnedPrev;
            }

            size--;
            modCount++;
            expectedModCount++;

            nextNodePrev = lastReturnedPrev;
            lastReturned = null;
        }
    }
}
~~~

Class **ListItr** is a non-static inner class because it needs direct access to the list's **head**, **tail**, **size**, and **modCount**. Users only receive the **Iterator<E>** interface from the **iterator()** method; the implementation class remains **private**.

### Analyzing next()

The **next()** method checks for structural modifications first, then checks **nextNode**:

~~~java
if (nextNode == null) {
    throw new NoSuchElementException();
}
~~~

If no nodes remain, the method throws **NoSuchElementException**. If one remains, it saves the just-returned node along with its predecessor, then advances **nextNode** to the next node.

The method does not alter the list's links. It only updates the iterator's traversal state.

### Analyzing remove()

First, the iterator checks for structural modifications and verifies there was a valid **next()** call:

~~~java
if (lastReturned == null) {
    throw new IllegalStateException();
}
~~~

If **lastReturnedPrev** is **null**, the just-returned node is the head node. We update **head** to **nextNode**. Otherwise, we connect the previous node to the node after the removed node:

~~~java
if (lastReturnedPrev == null) {
    head = nextNode;
} else {
    lastReturnedPrev.next = nextNode;
}
~~~

If the removed node is **tail**, **tail** must be updated to its predecessor:

~~~java
if (lastReturned == tail) {
    tail = lastReturnedPrev;
}
~~~

Finally, decrement the size, increment the modification counter, synchronize the iterator's expected counter, and adjust the traversal state:

~~~java
size--;
modCount++;
expectedModCount++;

nextNodePrev = lastReturnedPrev;
lastReturned = null;
~~~

The last two steps are crucial:

- **nextNodePrev** must step back to the node preceding the just-removed node. Otherwise, the next call to **next()** will record a detached node as the predecessor.
- **lastReturned = null** marks that the removal allowance from the previous **next()** call has been consumed. Another call to **remove()** will be rejected until a new **next()** call occurs.

## 5. Removing Head, Middle, and Tail Nodes

Consider the list:

~~~text
[A] -> [B] -> [C] -> null
 ^
head
                 ^
                tail
~~~

### Case 1: Removing the Head Node

Call **next()** to get A, then call **remove()**.

Before removal:

- **lastReturned** is A.
- **lastReturnedPrev** is **null**.
- **nextNode** is B.

Because the node to remove is `head`, update:

~~~java
head = nextNode;
~~~

Result:

~~~text
head
 |
 v
[B] -> [C] -> null
        ^
       tail
~~~

**nextNodePrev** is reset to **null**. The next call to **next()** returns B and correctly records that B is now the head node.

### Case 2: Removing a Middle Node

Call **next()** twice to get A then B, then call **remove()**.

Before removal:

- **lastReturned** is B.
- **lastReturnedPrev** is A.
- **nextNode** is C.

Connect A directly to C:

~~~java
lastReturnedPrev.next = nextNode;
~~~

Result:

~~~text
head
 |
 v
[A] --------> [C] -> null
                 ^
                tail
~~~

**nextNodePrev** remains A. Thus, if the next call returns C and the user calls **remove()**, the iterator still knows the node preceding C is A.

### Case 3: Removing the Tail Node

Call **next()** until receiving C, then call **remove()**.

Before removal:

- **lastReturned** is C.
- **lastReturnedPrev** is B.
- **nextNode** is **null**.
- **tail** is C.

Update the link and tail:

~~~java
lastReturnedPrev.next = nextNode;
tail = lastReturnedPrev;
~~~

Result:

~~~text
head
 |
 v
[A] -> [B] -> null
         ^
        tail
~~~

After removal, **nextNode** is still **null**, so **hasNext()** returns **false**. If a new element is later added to the list, **addLast()** will link that element from the new tail, B.

### Single-Node List Case

If the list contains only A, then upon calling **next()**:

- **lastReturned** is A.
- **lastReturnedPrev** is **null**.
- **nextNode** is **null**.
- Both **head** and **tail** are A.

When **remove()** is called, both conditions apply:

- **head = nextNode**, so `head` becomes **null**.
- **lastReturned == tail**, so `tail` becomes **lastReturnedPrev**, which is also **null**.

Size drops to 0. The list returns to a valid empty state.

## 6. Why Must nextNodePrev Be Adjusted After Removal?

This is an easy mistake to make when implementing an iterator for a singly linked list yourself.

Suppose the iterator has returned A in the list A → B → C. The state before removal is:

- **lastReturned = A**
- **lastReturnedPrev = null**
- **nextNodePrev = A**
- **nextNode = B**

If you only update **head = B** and forget to update **nextNodePrev**, the **nextNodePrev** field still points to A, even though A has been removed from the list.

When calling **next()** to get B, the iterator will assign:

~~~java
lastReturnedPrev = nextNodePrev;
~~~

As a result, **lastReturnedPrev** points to the deleted node A. If B is later removed, the code may relink through a node that no longer belongs to the list, corrupting the structure.

Therefore, after removing the last returned node, you must set:

~~~java
nextNodePrev = lastReturnedPrev;
~~~

This rule applies to all three positions:

- Removing head: the previous node becomes **null**.
- Removing middle: the previous node remains the node preceding the removed node.
- Removing tail: the previous node remains the node that newly became `tail`.

## 7. Iterator State and Exceptions

| Situation | Outcome |
|---|---|
| Call `remove()` before `next()` | `IllegalStateException` |
| Call `next()`, then `remove()` | Removes the last returned element |
| Call `next()`, `remove()`, then `remove()` again | `IllegalStateException` |
| Call `next()` again after `remove()` | Returns the next unremoved element |
| Call `hasNext()` multiple times before `remove()` | Does not forfeit the right to call `remove()` |
| Collection structurally modified externally | May throw `ConcurrentModificationException` |
| Iterator does not support removal | `UnsupportedOperationException` |

In the implementation above, **hasNext()** also checks **modCount**. This is the example's choice to detect modifications outside the iterator as soon as checking for remaining elements. Some iterators in the Java standard library only perform the fail-fast check in **next()** or **remove()**. Specific behavior must follow the contract of the iterator in use.

When the iterator itself calls **remove()**, it increments **expectedModCount** alongside **modCount**. Therefore, changes made by the iterator itself are not treated as external modifications.

Fail-fast is a best-effort detection mechanism, not synchronization. Do not use **ConcurrentModificationException** as a way to guard multithreaded access.

## 8. Complexity and Comparison with Doubly Linked Lists

In a singly linked list, if the iterator already holds the node preceding the element to remove, relinking requires updating only one reference:

~~~java
previous.next = nextNode;
~~~

Thus, removing the identified node has **O(1)** complexity. Traversing to reach that node still requires **O(n)** in the general case.

If the iterator did not store the previous node, when removing a middle node it would have to traverse again from `head` to find the predecessor. That approach can add O(n) per removal, which is especially disadvantageous when removing many elements.

With a doubly linked list, each node has both **prev** and **next** references. The iterator can update the preceding and succeeding nodes directly from the node to be removed. Managing links is simpler in some cases, but each node consumes extra memory for the **prev** reference.

Neither structure is universally better. A singly linked list saves one reference per node but needs to store the predecessor in the iterator for efficient removal. A doubly linked list uses more memory to support backward traversal and convenient bidirectional updates.

## 9. Testing with JUnit 5

Tests should verify not only the removed element, but also the post-removal list structure, subsequent traversal order, and iterator state conditions.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class SinglyLinkedListIteratorTest {

    private static <E> List<E> valuesOf(Iterable<E> source) {
        List<E> values = new ArrayList<>();

        for (E value : source) {
            values.add(value);
        }

        return values;
    }

    @Test
    void removesHeadAndContinuesFromNewHead() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");
        values.addLast("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(List.of("B", "C"), valuesOf(values));
        assertEquals("B", iterator.next());
    }

    @Test
    void removesMiddleAndKeepsNextNodeReachable() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");
        values.addLast("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(List.of("A", "C"), valuesOf(values));
        assertEquals("C", iterator.next());
    }

    @Test
    void removesTailAndUpdatesTailForLaterAppend() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");
        values.addLast("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        iterator.remove();

        assertFalse(iterator.hasNext());
        assertEquals(List.of("A", "B"), valuesOf(values));

        values.addLast("D");
        assertEquals(List.of("A", "B", "D"), valuesOf(values));
    }

    @Test
    void removesOnlyNodeAndAllowsAddingAgain() {
        SinglyLinkedList<Integer> values = new SinglyLinkedList<>();
        values.addLast(7);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(7, iterator.next());
        iterator.remove();

        assertEquals(0, values.size());
        assertFalse(values.iterator().hasNext());

        values.addLast(9);
        assertEquals(List.of(9), valuesOf(values));
    }

    @Test
    void removeRequiresOneUnremovedNextCall() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");

        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);

        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void hasNextDoesNotInvalidateRemovePermission() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");
        values.addLast("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        iterator.remove();

        assertEquals(List.of("B"), valuesOf(values));
    }

    @Test
    void externalStructuralModificationTriggersFailFast() {
        SinglyLinkedList<String> values = new SinglyLinkedList<>();
        values.addLast("A");

        Iterator<String> iterator = values.iterator();
        values.addLast("B");

        assertThrows(ConcurrentModificationException.class,
                iterator::next);
    }
}
~~~

The cases above cover:

- Removing head, middle, and tail nodes.
- Removing the sole node and adding elements again.
- Disallowing removal before `next()` or removing twice.
- Calling `hasNext()` multiple times while preserving `remove()` permission.
- Detecting external structural modifications per the fail-fast policy.

Additional tests with **null** elements should be included if the list permits null. Removal must not rely on element values; the iterator identifies the node to delete via the **lastReturned** reference. Thus, two nodes with equal data or null data remain two distinct positions in the list.

## 10. Checklist Before Finalizing remove()

1. Does **remove()** delete only the element returned by the most recent `next()` call?
2. Is `remove()` rejected when `next()` has not been called yet?
3. Is a second `remove()` rejected if a new `next()` has not been called yet?
4. When removing `head`, does **head** point to the next node?
5. When removing a middle node, is the previous node connected to the subsequent node?
6. When removing `tail`, is **tail** updated to the predecessor node?
7. When removing the sole node, do both **head** and **tail** become `null`?
8. Does **size** decrease exactly once?
9. Is **nextNodePrev** adjusted so it does not point to the deleted node?
10. Is **expectedModCount** updated after the iterator's own removal operation?
11. Does the iterator continue returning subsequent elements in the proper order?
12. Are the fail-fast policy and exceptions tested?

## Self-Assessment

1. According to the `Iterator` contract, which element does `remove()` delete?
2. Why does a singly linked list need to hold the node preceding the last returned element?
3. When removing the head node, which field must be updated?
4. When removing the tail node, why must `tail` be updated?
5. Why must `nextNodePrev` be reset after a successful `remove()`?
6. What happens if `remove()` is called twice in a row without `next()` in between?
7. Why can removing an identified node be O(1) when the iterator holds the predecessor node?
8. When the iterator itself removes a node, why must `expectedModCount` be updated?

**Answer hints:** `remove()` deletes the element returned by the most recent `next()` call and may only be called once for that `next()`. A singly linked list needs the predecessor node to link it to the next node. Removing `head` updates `head`; removing `tail` updates `tail` to the previous node. After removal, `nextNodePrev` must point to a predecessor node still in the list, not the deleted node. Calling `remove()` twice consecutively throws `IllegalStateException`. Once the previous node and target node are known, only one link needs to be changed, so removal is O(1). The iterator increments `expectedModCount` along with `modCount` so it does not treat its own modification as an external edit.
