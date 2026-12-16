# Implementing hasNext() and next() When the Last Node Points to null

In a singly linked list, each node holds an element and a reference to the next node. The last node has no subsequent node, so its `next` is `null`. An iterator can leverage this exact convention to know when traversal ends: when the traversal pointer points to a node, elements remain; when the pointer is `null`, the list is exhausted.

When implementing `Iterator<E>` yourself, have the iterator's cursor point to **the next node to be returned**. `hasNext()` only checks whether the cursor is non-`null`. `next()` must retrieve the value at the current node, advance the cursor to the next node, and return the retrieved value. If the cursor is already `null`, `next()` must throw `NoSuchElementException`; never use `null` as an end-of-sequence signal because that is not the behavior of the `Iterator` contract.

## Objectives

After this lesson, you will be able to:

- Describe the relationship between `head`, `tail`, `node.next`, and the iterator cursor in a singly linked list.
- Implement `hasNext()` using the check `cursor != null`.
- Implement `next()` to return the right element and advance the cursor via `node.next`.
- Handle empty lists, single-node lists, multi-node lists, and calls to `next()` after exhaustion.
- Explain the policy when the list is modified while an iterator is active.

## List Structure and Termination Convention

A singly linked list typically has the following components:

- `head`: the first node; `null` when the list is empty.
- `tail`: the last node; `null` when the list is empty.
- `node.next`: reference to the next node; `null` at the last node.
- `size`: the number of nodes currently in the list.
- Iterator `cursor`: the node to be returned on the next call to `next()`.

Example of a list with three elements:

```text
head
  |
  v
+-------+    +-------+    +-------+
|  "A"  | -> |  "B"  | -> |  "C"  | -> null
+-------+    +-------+    +-------+
                            ^
                           tail
```

During traversal, `cursor` points successively to A, B, C, and then becomes `null`:

```text
Turn 1: cursor -> [A] -> [B] -> [C] -> null
Turn 2:           [A]    cursor -> [B] -> [C] -> null
Turn 3:           [A] -> [B]    cursor -> [C] -> null
Turn 4:           [A] -> [B] -> [C]    cursor = null
```

When `cursor` is `null`, the iterator has no more nodes to return. This does not depend on the element value inside the node; the termination state is represented by the node reference, not by the element's content.

## Contract of hasNext() and next()

`Iterator<E>` has two core operations for traversal:

| Method | Responsibility | What not to do |
|---|---|---|
| `hasNext()` | Indicates whether there is a next node to return | Do not move the cursor or consume an element |
| `next()` | Returns the element at cursor and advances cursor to the next node | Do not return `null` to signal completion; do not stay at the just-returned node |

The two methods coordinate according to this rule:

```mermaid
flowchart TD
    A[Client calls hasNext] --> B{cursor == null?}
    B -->|Yes| C[Return false]
    B -->|No| D[Return true]
    D --> E[Client calls next]
    E --> F{cursor == null?}
    F -->|Yes| G[Throw NoSuchElementException]
    F -->|No| H[Read cursor.value]
    H --> I[cursor = cursor.next]
    I --> J[Return the read element]
```

`hasNext()` can be called multiple times consecutively without changing the result or traversal position, provided the list is not modified in a way that affects the iterator. Clients commonly use `while (iterator.hasNext())` before calling `next()`.

## Implementing an Iterator for a Singly Linked List

The example below uses Java 17. The list maintains `head`, `tail`, and `size`; `addLast` appends a new node at the end. The iterator is an anonymous class with its own cursor for each call to `iterator()`.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class SinglyLinkedList<E> implements Iterable<E> {
    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    public void addLast(E value) {
        Objects.requireNonNull(value, "value");

        Node<E> newNode = new Node<>(value);
        if (head == null) {
            head = newNode;
            tail = newNode;
        } else {
            tail.next = newNode;
            tail = newNode;
        }

        size++;
        modCount++;
    }

    public int size() {
        return size;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<>() {
            private Node<E> cursor = head;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor != null;
            }

            @Override
            public E next() {
                checkForComodification();
                if (cursor == null) {
                    throw new NoSuchElementException("Reached the end of the list");
                }

                E value = cursor.value;
                cursor = cursor.next;
                return value;
            }
        };
    }

    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
        }
    }
}
```

In the example, `addLast` rejects `null` to keep the API's data rules explicit. Even so, the iterator's termination condition remains `cursor == null`, meaning a check on the node reference. If another design permits `null` elements, the iterator can still traverse properly by checking the current node rather than checking `cursor.value`.

### Why Must next() Read Before Advancing?

Suppose `cursor` points to node A. We need to keep the value A before moving `cursor` to B:

```java
E value = cursor.value;  // Save the element to return.
cursor = cursor.next;    // Advance to the next node.
return value;            // Return the saved element.
```

If you advance `cursor` first and then read `cursor.value`, the iterator will skip the first node. If you forget to advance `cursor`, every call to `next()` will return the same element and the loop may never terminate.

### Role of modCount in the Example

`modCount` counts the number of times the list has been structurally modified. The iterator records this value at creation time in `expectedModCount`. Before each traversal operation, the iterator compares the two values; if they differ, it throws `ConcurrentModificationException`. This is a fail-fast choice to help detect adding nodes to the list while an iterator is active.

`ConcurrentModificationException` does not mean the list is thread-safe. `modCount` only assists in detecting certain improper modifications; it does not lock data, guarantee visibility across threads, or replace synchronization. If the application requires concurrent access, a dedicated data protection mechanism must be designed.

## Tracing the Cursor Across Cases

### Empty List

When `head == null`, the iterator is created with `cursor == null`:

1. `hasNext()` returns `false`.
2. `next()` throws `NoSuchElementException`.
3. No node is accessed.

### Single-Node List

Suppose both `head` and `tail` point to node A, and `A.next == null`:

1. Initially `cursor` points to A, so `hasNext()` returns `true`.
2. `next()` saves value A, then sets `cursor` to `A.next`, which is `null`.
3. The next call to `hasNext()` returns `false`.
4. Calling `next()` again throws `NoSuchElementException`.

### Multi-Node List

With A → B → C → `null`, each call to `next()` returns one node and advances exactly one link. After returning C, `cursor` receives `C.next`, which is `null`; traversal ends naturally.

| Cursor state | `hasNext()` | `next()` |
|---|---|---|
| Points to A | `true` | Returns A, moves to B |
| Points to B | `true` | Returns B, moves to C |
| Points to C | `true` | Returns C, moves to `null` |
| Equals `null` | `false` | Throws `NoSuchElementException` |

## Client Usage

The client only needs to know that the list implements `Iterable<E>`. The client does not need to access `Node`, `head`, or `tail`:

```java
SinglyLinkedList<String> names = new SinglyLinkedList<>();
names.addLast("An");
names.addLast("Bình");
names.addLast("Chi");

for (String name : names) {
    System.out.println(name);
}
```

The `for-each` loop automatically calls `iterator()`, checks `hasNext()`, and retrieves each element with `next()`. If direct control is needed, the client can use:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String current = iterator.next();
    System.out.println(current);
}
```

Each call to `names.iterator()` creates a new cursor starting at `head`. Because the cursor lives inside the iterator object, two traversals do not share positions:

```java
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
```

## Modifying the List While an Iterator Is Active

The example chooses a fail-fast policy: if `addLast` is called after the iterator is created, `modCount` changes and the next call to `hasNext()` or `next()` throws `ConcurrentModificationException`. This prevents clients from accidentally relying on undefined data-modification behavior.

A simpler implementation might omit `modCount` and let the cursor follow existing links. In that case, the behavior of adding a node depends on the timing of the addition and the cursor position: if a new node is appended before the cursor reaches the last node, the iterator may continue to the new node; if the cursor is already `null`, the iterator will not go back to find the newly added node. Such behavior is often confusing unless explicitly documented.

Choose a policy intentionally:

- **Fail-fast:** detects external structural modifications and fails early; suitable when catching programming errors in unsynchronized collections.
- **Snapshot:** copies elements when creating the iterator; traversal is unaffected by subsequent additions/removals, at the cost of O(n) time and memory to create the snapshot.
- **Live or weakly consistent:** use only when the API specifies precisely how the iterator observes modifications and the data structure supports that policy.

Fail-fast is not guaranteed to detect every change in every scenario and does not make the list thread-safe. Do not use fail-fast exceptions as a coordination mechanism between threads.

## Common Implementation Mistakes

- **Using `cursor.value == null` to check for the end of elements:** an element's value is not the termination state. Check `cursor == null`.
- **Returning `null` at the end of the list:** violates the `Iterator.next()` contract. Throw `NoSuchElementException`.
- **Not advancing the cursor:** `next()` repeatedly returns the same node and the loop may run forever.
- **Advancing the cursor before saving the value:** the first element is skipped.
- **Letting `hasNext()` mutate the cursor:** calling `hasNext()` multiple times will lose elements or shift the traversal position.
- **Returning the same iterator to multiple clients:** traversals share a cursor and interfere with each other. Create a new iterator with its own cursor.
- **Not updating `tail` when adding the first node:** the list can enter an invalid state on subsequent additions.
- **Treating fail-fast as synchronization:** `modCount` does not protect the structure from concurrent access.

## Testing Edge Cases

Tests should verify both return values and cursor state after each operation:

| Case | Expected outcome |
|---|---|
| Empty list | `hasNext()` is `false`; `next()` throws `NoSuchElementException` |
| One element | Returns the element once; afterward `hasNext()` is `false` |
| Multiple elements | Returns all elements in link order from `head` to the last node |
| Repeated `hasNext()` calls | Result does not change and cursor does not advance |
| Calling `next()` after last element | Throws `NoSuchElementException` |
| Two iterators on the same list | Each iterator starts from `head` and keeps its own cursor |
| Adding an element after creating iterator | Under the example's fail-fast policy, the next traversal operation throws `ConcurrentModificationException` |
| Adding `null` | `addLast` throws `NullPointerException` per the example's data policy |

JUnit 5 test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SinglyLinkedListTest {
    @Test
    void emptyListHasNoNextElement() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        Iterator<String> iterator = list.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void oneNodeIsReturnedExactlyOnce() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        Iterator<String> iterator = list.iterator();

        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceCursor() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        list.addLast("B");
        Iterator<String> iterator = list.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorsHaveIndependentCursors() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        list.addLast("B");
        Iterator<String> first = list.iterator();
        Iterator<String> second = list.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
    }

    @Test
    void structuralChangeTriggersFailFastCheck() {
        SinglyLinkedList<String> list = new SinglyLinkedList<>();
        list.addLast("A");
        Iterator<String> iterator = list.iterator();
        list.addLast("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

These test cases cover the `cursor == null` state, advancing the cursor by exactly one node per `next()` call, the statelessness of `hasNext()`, independence between two iterators, and the chosen structural modification policy.

## Key Takeaways

For a singly linked list whose last node points to `null`, the iterator cursor points to the next node to be returned. `hasNext()` only checks that the cursor is non-`null`; `next()` checks for exhaustion, saves the current value, advances the cursor to `cursor.next`, and returns the value. When `cursor` is `null`, `next()` must throw `NoSuchElementException`. Keeping these operations separated ensures traversal stays in order, never skips a node, and terminates accurately.
