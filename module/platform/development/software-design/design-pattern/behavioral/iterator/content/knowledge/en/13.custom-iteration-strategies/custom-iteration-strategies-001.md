# Forward and Reverse Traversal with the Same Element Type

## Learning Objectives

After this lesson, you will be able to:

- Design a collection that provides both forward and reverse traversal without changing the element type.
- Explain why `iterator()` should have a clear default order and why alternative orders need named APIs.
- Implement an iterator with an independent cursor for each traversal direction.
- Provide an `Iterable<E>` view so clients can use `for-each` in reverse order.
- Choose an implementation suitable for arrays, linked lists, and other data structures.
- Test ordering, independent iterators, empty collections, and structural modifications during traversal.

## One Collection, Two Traversal Directions

A collection usually has a default traversal order. For a task list, that order might be insertion order. However, there are situations where a client needs to traverse the same elements in the opposite direction: displaying the newest history first, processing steps from end to beginning, or undoing a sequence of operations.

Two traversal directions do not require two different element types or two different collections. The same `Sequence<E>` can provide:

- `iterator()` to traverse from beginning to end in the default order.
- `reverseIterator()` to traverse from end to beginning.
- `reversed()` returning an `Iterable<E>` view, allowing clients to use `for-each` syntax in reverse order.

Each iterator has its own cursor. Creating a forward iterator does not alter the cursor of a reverse iterator; creating two reverse iterators also produces two independent traversals.

```mermaid
flowchart TD
    A["Sequence<E>"] --> B["iterator()"]
    A --> C["reverseIterator()"]
    A --> D["reversed(): Iterable<E>"]
    B --> E[Cursor 0 to n-1]
    C --> F[Cursor n-1 to 0]
    D --> G["for-each calls reverseIterator()"]
    E --> H[Same element type E]
    F --> H
    G --> H
```

The key idea is changing the **traversal strategy and order**, without changing the data type the client receives.

## Why Should iterator() Represent Only One Default Order?

`Iterable<E>` defines a single `iterator()` method to start a traversal. The `for-each` loop invokes this method. Therefore, if a collection implements `Iterable<E>`, clients can predict the default order when writing:

```java
for (Task task : tasks) {
    process(task);
}
```

If `iterator()` changed direction based on a global flag or hidden state, the same code could traverse in different directions without the call site showing it. This makes the API hard to read and error-prone when multiple clients traverse concurrently.

Keep `iterator()` for a contractually stable default order, and give alternative strategies explicit names:

```java
for (Task task : tasks) {                 // forward: oldest to newest
    process(task);
}

for (Task task : tasks.reversed()) {      // reverse: newest to oldest
    process(task);
}
```

Both loops receive `Task`. Clients do not need to change variable types, write another collection class, or manipulate indices manually.

## Contract of Forward and Reverse Iterators

Before implementing, clearly define the following points:

| Aspect | Forward Traversal | Reverse Traversal |
|---|---|---|
| First element | Element at logical position 0. | Element at logical position `size - 1`. |
| Next step | Increment position in collection order. | Decrement position in collection order. |
| Last element | Element at logical position `size - 1`. | Element at logical position 0. |
| Empty collection | No elements. | No elements. |
| Element type | `E`. | `E`. |
| New iterator | Starts again from the beginning. | Starts again from the end. |

If the collection allows duplicate elements, both iterators still return all occurrences. Reverse traversal reverses the order of appearance; it does not deduplicate elements.

If the collection's default order is not guaranteed, you cannot promise that the reverse iterator is the exact reversal of the forward iterator. To guarantee a reversal relationship, the collection must have a deterministic underlying order for both strategies.

## Cursors for Two Traversal Directions

For an index-accessible structure, the cursor can be an integer:

- The forward iterator initializes `cursor = 0`, returns `elements[cursor]`, and then increments the cursor.
- The reverse iterator initializes `cursor = size - 1`, returns `elements[cursor]`, and then decrements the cursor.

The remaining-elements condition also differs:

```java
// Forward
boolean hasNext() {
    return cursor < size;
}

// Reverse
boolean hasNext() {
    return cursor >= 0;
}
```

In both directions, `next()` retains the same meaning under the `Iterator<E>` contract: it returns the next element in the current iterator's order. For a reverse iterator, "next" is the preceding element in the original order.

Do not store the cursor inside the collection. If the collection has only one shared cursor, two concurrent traversals will interfere with each other's positions. The cursor must belong to each iterator.

## Implementing Sequence<E> with Two Strategies

The example below uses an `ArrayList<E>` to store elements in insertion order. `iterator()` creates a forward iterator; `reverseIterator()` creates a reverse iterator; `reversed()` returns an `Iterable<E>` view for use with `for-each`.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Sequence<E> implements Iterable<E> {
    private enum Direction {
        FORWARD,
        REVERSE
    }

    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public E removeAt(int index) {
        E removed = elements.remove(index);
        modCount++;
        return removed;
    }

    public E set(int index, E element) {
        return elements.set(index, element);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new DirectionalIterator(Direction.FORWARD);
    }

    public Iterator<E> reverseIterator() {
        return new DirectionalIterator(Direction.REVERSE);
    }

    public Iterable<E> reversed() {
        return this::reverseIterator;
    }

    private final class DirectionalIterator implements Iterator<E> {
        private final Direction direction;
        private final int expectedModCount = modCount;
        private int cursor;

        private DirectionalIterator(Direction direction) {
            this.direction = direction;
            this.cursor = direction == Direction.FORWARD
                    ? 0
                    : elements.size() - 1;
        }

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return direction == Direction.FORWARD
                    ? cursor < elements.size()
                    : cursor >= 0;
        }

        @Override
        public E next() {
            checkForComodification();
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            E value = elements.get(cursor);
            cursor += direction == Direction.FORWARD ? 1 : -1;
            return value;
        }
    }
}
```

### Design Analysis

1. `Sequence<E>` implements `Iterable<E>`, so the default `for-each` loop calls `iterator()` and traverses forward.
2. `reverseIterator()` creates a new `DirectionalIterator` with direction `REVERSE`.
3. `reversed()` returns an `Iterable<E>` view. Each time a client calls `iterator()` on the view, the method reference calls `reverseIterator()` and creates a new reverse cursor.
4. Both iterators return the same type `E`; no casting or element conversion is required.
5. `expectedModCount` is captured when the iterator is created. `add` and `removeAt` increment `modCount`, so structural modifications outside the traversal cause the iterator to fail-fast.
6. `set` only replaces a value at an existing position, so it does not increment `modCount` under this example's contract.

The iterator does not override `remove()`, so the default `Iterator` method throws `UnsupportedOperationException`. If removal through the iterator is needed in both directions, you must clearly define how the cursor is updated after removal and update `expectedModCount` as an operation owned by the iterator itself.

`modCount` here only illustrates fail-fast behavior in an unsynchronized collection. It does not make `Sequence` thread-safe and does not guarantee detection of all concurrent modifications.

## Using Both Directions with for-each

Clients can traverse forward using the collection itself and traverse backward through the view:

```java
Sequence<String> history = new Sequence<>();
history.add("Log in");
history.add("Open document");
history.add("Save changes");

System.out.println("Chronological:");
for (String action : history) {
    System.out.println(action);
}

System.out.println("Newest first:");
for (String action : history.reversed()) {
    System.out.println(action);
}
```

Output:

```text
Chronological:
Log in
Open document
Save changes

Newest first:
Save changes
Open document
Log in
```

`reversed()` is a view that creates a new iterator on each traversal rather than copying the list. Therefore, if the collection changes before a new loop starts, the new reverse iterator reflects the current state. If the collection is structurally modified while an iterator is running, the example iterator detects the change on a best-effort fail-fast basis.

## Using an Explicit Iterator When Loop Control Is Needed

`for-each` works well when processing all elements. If you need early termination, multiple conditions, or to pass an iterator to another algorithm, you can obtain an iterator explicitly:

```java
Iterator<String> newestFirst = history.reverseIterator();
while (newestFirst.hasNext()) {
    String action = newestFirst.next();
    if (action.equals("Open document")) {
        break;
    }
    audit(action);
}
```

The reverse iterator still adheres to the `Iterator<E>` interface, so clients can use the same control patterns as with a forward iterator. The only difference is the order in which elements are returned.

If a client only needs a single reverse pass, `reverseIterator()` suffices. If you want to pass a reverse-iterable source to a method accepting `Iterable<E>`, use `reversed()`:

```java
static <T> void printAll(Iterable<T> source) {
    for (T value : source) {
        System.out.println(value);
    }
}

printAll(history);            // forward
printAll(history.reversed()); // reverse
```

Both calls share the same signature and element type. The traversal strategy is expressed by the argument passed in.

## Multiple Iterators and Nested Traversal

Each iterator must own its own cursor. This allows two traversals to coexist:

```java
Iterator<String> forward = history.iterator();
Iterator<String> backward = history.reverseIterator();

System.out.println(forward.next());  // Log in
System.out.println(backward.next()); // Save changes
System.out.println(forward.next());  // Open document
System.out.println(backward.next()); // Open document
```

`forward`'s cursor advances from 0; `backward`'s cursor moves down from the last position. Advancing one iterator does not affect the other.

The `reversed()` view can also be nested with the original collection:

```java
for (String first : history) {
    for (String last : history.reversed()) {
        compare(first, last);
    }
}
```

Each loop calls `iterator()` on its respective source. For n elements, the example produces n² pairs and has O(n²) cost; the purpose is to illustrate independent traversal state. If the collection is structurally modified while iterators are active, the example iterators can detect the change via `modCount`.

## Using ListIterator When the Structure Is Truly a List

If the data is already represented as a `List<E>`, Java provides `ListIterator<E>` for bidirectional traversal over a single cursor:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));

ListIterator<String> cursor = names.listIterator();
while (cursor.hasNext()) {
    System.out.println(cursor.next());
}

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
```

After the first loop, the cursor is at the end of the list. The second loop uses `previous()` to walk backward. If you need to start in reverse immediately, position the cursor at the end:

```java
ListIterator<String> reverse = names.listIterator(names.size());
while (reverse.hasPrevious()) {
    System.out.println(reverse.previous());
}
```

`ListIterator` fits well when clients need to control a bidirectional cursor, access `nextIndex()`/`previousIndex()`, or modify elements via `add`, `set`, and `remove`. For a custom collection that does not want to expose full `List` semantics, separate `iterator()` and `reverseIterator()` APIs can be clearer.

Do not implement `ListIterator` just to get a reverse loop if the collection is not index-positioned or cannot properly define bidirectional rules. Choose the interface according to the contract the collection actually supports.

## Reverse Strategies by Storage Structure

Not every structure supports reverse traversal at the same cost.

| Structure | Forward Traversal | Reverse Traversal | Cost / Extra Memory |
|---|---|---|---|
| Array or `ArrayList` | Cursor increments index. | Cursor decrements index. | O(1) to create iterator; O(n) for full traversal. |
| Doubly linked list | Follow `next` links. | Follow `previous` links from tail. | O(1) to create iterator if tail exists; O(n) for traversal. |
| Singly linked list | Follow `next` links. | Can use a node stack or build a snapshot. | Typically O(n) extra memory or re-traversing from head for each element. |
| Tree | Follow chosen traversal order, e.g., inorder. | Can invert order using a stack or visit branches in reverse rule. | Typically O(h) stack memory where h is tree height. |
| Forward-only data stream | Read sequentially from source. | Cannot naturally go backward unless source supports it. | Must buffer data or open a reverse-readable source. |

### Arrays and ArrayList

This is the simplest case. The reverse iterator initializes the index at `size - 1` and decrements by one after each element. There is no need to copy the list or reverse data in place. Reversing in place would mutate the original collection's order and affect every client.

### Doubly Linked List

If each node has both `next` and `previous`, the reverse iterator can start at the tail and follow `previous`. If the collection keeps a tail reference, creating the iterator can be O(1). Without a tail, the last node must be located before traversal.

### Singly Linked List

Nodes only point to the next element, so you cannot step backward from the current node to the previous one. A reverse iterator can use a stack containing nodes in forward order and then pop from the end; this requires O(n) memory. Another option is creating a list snapshot and traversing with a decreasing index. Do not pretend reverse traversal takes O(1) per step when the structure does not support it.

### Trees and Traversal Strategies

For a binary search tree, an inorder traversal typically yields keys in ascending order. Reverse traversal can use reverse inorder: visit the right subtree, the current node, and then the left subtree. A stack holding the path ensures each node is visited once. Both directions still return the same element type; only the node visitation order changes.

## Snapshot View or Live View?

`reversed()` in the example is a live view: it does not copy elements when created. Each time `iterator()` is called on the view, the new reverse iterator reads the current state of the collection.

Another API might choose a snapshot view:

```java
public Iterable<E> reversedSnapshot() {
    List<E> copy = new ArrayList<>(elements);
    return () -> new Iterator<E>() {
        private int cursor = copy.size() - 1;

        @Override
        public boolean hasNext() {
            return cursor >= 0;
        }

        @Override
        public E next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return copy.get(cursor--);
        }
    };
}
```

A snapshot view preserves the sequence of elements at the time `reversedSnapshot()` is called. Subsequent structural modifications do not affect the snapshot. In exchange, creating the snapshot costs O(n) time and O(n) memory.

These two semantics differ:

| Characteristic | Live Reversed View | Snapshot Reversed View |
|---|---|---|
| Copy on view creation | No | Yes |
| Sees changes made before iterator creation | Yes, because the iterator reads current state. | No, because data was captured when creating the snapshot. |
| Structural modification while iterator runs | Can fail-fast per contract. | Does not affect the snapshot structure. |
| View creation cost | O(1) | O(n) |
| Extra memory | O(1) for view and cursor | O(n) for the copy |

The API name should make it clear if a snapshot is returned. If `reversed()` is a live view, documentation must clearly state when the iterator is created and how collection changes affect it.

## Ordering and Collection Modification During Traversal

For a live iterator, a modification policy must be defined. Common options include:

- **Fail-fast:** the iterator detects certain structural modifications outside the iterator and throws `ConcurrentModificationException`.
- **Snapshot:** the iterator continues traversing a capture created at the start.
- **Weakly consistent:** the iterator may reflect some concurrent updates without guaranteeing a consistent snapshot.

The `Sequence<E>` example chooses fail-fast for `add` and `removeAt`. `set` does not increment `modCount` because it does not change element count or positions. The reverse iterator must check versions just like the forward iterator; checking only one direction leads to inconsistent behavior between the two APIs.

Fail-fast is only best-effort and does not make the collection thread-safe. A plain `modCount` does not replace locking. If multiple threads modify and traverse concurrently, use synchronization or a concurrent collection with appropriate semantics.

## Testing Two Traversal Directions

Tests should verify both element ordering and iterator state independence.

| Case | Expected Result |
|---|---|
| Forward traversal of non-empty list | Returns all elements from start to end. |
| Reverse traversal of non-empty list | Returns the same elements in reverse order. |
| Traversing empty collection in both directions | `hasNext()` returns `false`; `next()` throws `NoSuchElementException`. |
| Creating two forward iterators | The two iterators' cursors are independent. |
| Creating forward and reverse iterators | Advancing one iterator does not change the other's cursor. |
| Traversing via `reversed()` twice | Each pass creates a new reverse iterator and starts again from the end. |
| Duplicate elements present | Both directions preserve occurrence counts. |
| Add/remove while live iterator is running | Iterator fails-fast according to the collection's contract. |
| Replacing a value with `set` | Does not invalidate the iterator under the example's contract. |
| Creating snapshot then modifying collection | Snapshot preserves the sequence of elements at creation time. |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SequenceTest {
    @Test
    void iteratesForwardAndBackwardWithSameElementType() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");

        List<String> forward = new ArrayList<>();
        for (String value : sequence) {
            forward.add(value);
        }

        List<String> backward = new ArrayList<>();
        for (String value : sequence.reversed()) {
            backward.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C"), forward);
        assertEquals(Arrays.asList("C", "B", "A"), backward);
    }

    @Test
    void forwardAndReverseIteratorsHaveIndependentCursors() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");

        Iterator<String> forward = sequence.iterator();
        Iterator<String> reverse = sequence.reverseIterator();

        assertEquals("A", forward.next());
        assertEquals("C", reverse.next());
        assertEquals("B", forward.next());
        assertEquals("B", reverse.next());
    }

    @Test
    void emptySequenceHasNoNextInEitherDirection() {
        Sequence<String> sequence = new Sequence<>();
        Iterator<String> forward = sequence.iterator();
        Iterator<String> reverse = sequence.reverseIterator();

        assertFalse(forward.hasNext());
        assertFalse(reverse.hasNext());
        assertThrows(NoSuchElementException.class, forward::next);
        assertThrows(NoSuchElementException.class, reverse::next);
    }

    @Test
    void eachReversedTraversalStartsAtTheEnd() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");
        Iterable<String> reversed = sequence.reversed();

        assertEquals("C", reversed.iterator().next());
        assertEquals("C", reversed.iterator().next());
    }

    @Test
    void structuralChangeInvalidatesBothDirections() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        Iterator<String> forward = sequence.iterator();
        Iterator<String> reverse = sequence.reverseIterator();

        sequence.add("B");

        assertThrows(ConcurrentModificationException.class, forward::hasNext);
        assertThrows(ConcurrentModificationException.class, reverse::hasNext);
    }

    @Test
    void replacingValueDoesNotInvalidateIterator() {
        Sequence<String> sequence = new Sequence<>();
        sequence.add("A");
        sequence.add("B");
        Iterator<String> reverse = sequence.reverseIterator();

        sequence.set(1, "B2");

        assertEquals("B2", reverse.next());
        assertEquals("A", reverse.next());
    }
}
```

These tests verify `Sequence`'s contract on a single thread. Do not rely on `ConcurrentModificationException` to synchronize threads; fail-fast is strictly a best-effort bug-detection tool.

## Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one shared cursor in the collection | Two traversals overwrite each other's state. | Keep the cursor inside each iterator. |
| Switching direction via a global flag | Another client can flip the direction of an active traversal. | Pass the direction when creating the iterator. |
| Changing the element type during reverse traversal | Clients must cast or convert data unnecessarily. | Have both iterators return the same `E`. |
| Reversing the original collection before iterating | Mutates the default order and affects other clients. | Traverse backward with a separate cursor or view. |
| Making a copy without documenting it | O(n) cost and snapshot semantics remain hidden. | Name it clearly like `reversedSnapshot()` or document accordingly. |
| Assuming every structure supports O(1) backward steps | May incur O(n) time or extra memory. | Choose the algorithm based on the storage structure. |
| Checking modifications only in the forward iterator | The two directions behave inconsistently. | Apply the same versioning policy to both. |

## Conclusion

A collection can provide multiple traversal strategies while still returning the same element type `E`. Reserve `iterator()` for the default order; provide `reverseIterator()` or `reversed()` for clearly named reverse traversals. Each iterator holds its own cursor, while the collection determines how the cursor moves based on its storage structure. Explicitly document live vs. snapshot views, the modification policy, and the cost of reverse traversal. With that design, clients can choose a traversal order without depending on how the collection stores its elements.
