# Choosing to Support remove() or Publish a Read-Only Iterator

When designing a custom collection that supports Iterator, you must decide whether the iterator allows removing elements during traversal or provides read-only access. Both options are valid under the Java contract. `Iterator<E>` defines `remove()` as an optional operation, so the fact that a type is iterable does not mean its iterator can mutate the underlying collection.

This decision affects how clients use the collection, what state the iterator must store, how the collection handles structural changes, and which test cases are needed. State the policy clearly in the API and class documentation.

## 1. Distinguishing Collection Mutability from Iterator Mutability

There are two separate questions:

- Does the collection provide data-mutating operations such as `add()` or `remove()`?
- Does the returned iterator allow deleting the most recently traversed element via `Iterator.remove()`?

These two capabilities do not have to match. A collection can allow adding elements through `add()` while returning a read-only iterator. Conversely, a collection can allow deletion via its iterator even without offering a value-based remove method on the collection itself.

`Iterable<E>` only requires supplying `iterator()`. This interface does not promise that the collection is modifiable, nor does it promise that `remove()` is supported. `Iterator<E>` declares `remove()`, but the specification marks the operation as optional. If an implementation does not support it, it may throw `UnsupportedOperationException`.

| Design | Iterable? | Can call iterator.remove()? | Meaning |
|---|---|---|---|
| Mutable collection and iterator | Yes | Yes | Clients may delete the element just received through the iterator. |
| Collection has mutation API, read-only iterator | Yes | No | Only the collection's published methods may be used for updates. |
| Read-only or immutable collection | Yes | No | No path to modify structure through the public API. |
| Snapshot iterator | Yes | Usually no | Traversal reflects a snapshot of data at a specific point in time. |

The key is to document the actual contract accurately. Never let clients infer mutability solely from a class name, the `Iterable<E>` return type, or the presence of `remove()` on the `Iterator<E>` interface.

## 2. When Should You Support remove()?

Supporting `Iterator.remove()` fits when deleting elements during traversal is a natural operation on the collection. For example:

- The collection manages a task list and clients need to delete completed tasks right inside the traversal loop.
- The data structure can update safely after removing a node or element.
- The API wants to support a traverse-and-filter pattern where the iterator controls both reading and removing the current element.

When supported, the iterator must track the last returned element and adjust state after removal. For a linear list, the following state is typically needed:

- `cursor`: the position to be returned on the next call to `next()`.
- `lastReturned`: the most recently returned position; used to identify which element `remove()` is allowed to delete.
- `expectedModCount`: the structural version recorded when the iterator was created; used to detect external changes if the collection applies a fail-fast policy.

The `remove()` contract requires a preceding successful `next()` call, and each successful `next()` call permits only one removal. Calling `remove()` before `next()`, or calling it twice in a row without a new `next()`, must result in `IllegalStateException`. If the iterator does not support removal, it throws `UnsupportedOperationException`.

## 3. Implementing a Collection Whose Iterator Supports Removal

The example below builds `TaskSequence<E>` backed internally by an `ArrayList<E>`. The collection provides `add()` and `size()`; the iterator can remove the element just returned. The example uses `modCount` to detect external structural modifications.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class TaskSequence<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public int size() {
        return elements.size();
    }

    private void removeAt(int index) {
        elements.remove(index);
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new SequenceIterator();
    }

    private final class SequenceIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < elements.size();
        }

        @Override
        public E next() {
            checkForComodification();

            if (cursor >= elements.size()) {
                throw new NoSuchElementException();
            }

            lastReturned = cursor;
            return elements.get(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Must call next() successfully before remove()."
                );
            }

            TaskSequence.this.removeAt(lastReturned);

            // Subsequent elements shift left after removal.
            cursor = lastReturned;

            // Only one remove per successful next() call.
            lastReturned = -1;

            // Sync version after self-performed modification.
            expectedModCount = modCount;
        }
    }
}
~~~

This implementation demonstrates the following principles:

1. Each call to `iterator()` creates a new iterator, so every traversal has an independent `cursor` and `lastReturned`.
2. `hasNext()` only checks whether elements remain; it does not advance the cursor.
3. `next()` validates state, throws `NoSuchElementException` when exhausted, and records the position just returned.
4. `remove()` deletes only the most recently returned element. After removal, cursor moves back to the removed position because the next element has shifted into that slot.
5. The iterator updates `expectedModCount` after performing its own removal so traversal can continue validly.
6. If an element is added externally while the iterator is active, the versions mismatch and the iterator throws `ConcurrentModificationException` on the next check.

Usage example:

~~~java
TaskSequence<String> tasks = new TaskSequence<>();
tasks.add("Completed");
tasks.add("In progress");
tasks.add("Completed");

Iterator<String> iterator = tasks.iterator();

while (iterator.hasNext()) {
    String task = iterator.next();

    if (task.equals("Completed")) {
        iterator.remove();
    }
}

System.out.println(tasks.size()); // 1
~~~

The client does not need to adjust indices manually after removal. The iterator is responsible for keeping the traversal positioned at the next element.

This is an example for a linear collection. If the internal structure is a tree, linked list, or hash table, the removal algorithm and iterator state will differ. Let the collection perform the internal deletion appropriate to its data structure; clients only see the Iterator contract.

## 4. When Should You Publish a Read-Only Iterator?

A read-only iterator fits when the collection wants full control over all update paths, or when deletion during traversal has no clear meaning. Some cases include:

- Data originates from query results, configuration, or an external read-only source.
- The collection is a view created to display data to another component.
- Deletion must go through a dedicated domain workflow, such as checking permissions, audit logging, or updating multiple structures together.
- The collection wants to protect internal invariants and allow changes only through controlled methods.

You can hold an internal collection and return an iterator from an unmodifiable wrapper:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

public final class ReadOnlyIterationSequence<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();

    public void add(E element) {
        elements.add(element);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return Collections.unmodifiableList(elements).iterator();
    }
}
~~~

In this example, the collection still allows adding elements via `add()`, while the returned iterator forbids removal. `Collections.unmodifiableList(...)` creates an unmodifiable view; the view's iterator throws `UnsupportedOperationException` when a client calls `remove()`.

This is a valid design choice: mutability via the class's API and mutability via its iterator are published independently. If you want the collection to be completely immutable, omit `add()` as well and do not allow any mutable references to leak outward.

### Choosing a View or a Snapshot?

An unmodifiable view and a snapshot behave differently:

| Return strategy | Changes to original collection | Extra memory | Meaning |
|---|---|---|---|
| Unmodifiable view | Can be observed through the view | Usually just a wrapper | The view reads live data while blocking mutations through the view. |
| Snapshot | Does not affect captured data | Requires a copy of the data | The iterator traverses state copied at snapshot creation time. |

`Collections.unmodifiableList(elements)` in the example is a view, not a snapshot. If the internal collection changes after the iterator is created, traversal behavior depends on the underlying list's iterator. With `ArrayList`, external structural changes are normally detected via fail-fast behavior.

If a snapshot is needed, copy the data before creating the view:

~~~java
List<E> snapshot = Collections.unmodifiableList(
    new ArrayList<>(elements)
);
return snapshot.iterator();
~~~

A snapshot costs time and memory to copy, but traversal is unaffected by structural updates occurring after capture time. Weigh this cost when the collection is large or snapshots are created frequently.

## 5. Publishing an Explicit Contract for Clients

Removal capability cannot be reliably inferred from the `Iterator<E>` return type alone. That interface has no method such as `supportsRemove()`. Therefore, API documentation must state the policy explicitly.

If removal is supported, describe:

- Which element `remove()` deletes and what preconditions apply.
- Whether the iterator can continue traversing after removal.
- Whether the collection detects external structural modifications.
- Whether any limits apply when multiple iterators coexist.

If read-only, clearly state that `remove()` throws `UnsupportedOperationException`. Also explain whether other collection methods can mutate data, so clients do not confuse a read-only iterator with an immutable collection.

Example API documentation:

~~~java
/**
 * Traverses tasks in stored order.
 *
 * This iterator supports remove(): the operation deletes the element
 * most recently returned by next(). Only one remove() call is allowed
 * per successful next().
 *
 * Modifying the collection's structure through another method while
 * this iterator is active may cause the iterator to throw
 * ConcurrentModificationException.
 */
public Iterator<E> iterator() {
    return new SequenceIterator();
}
~~~

For a read-only iterator:

~~~java
/**
 * Returns a read-only iterator in storage order.
 *
 * This iterator does not support remove() and will throw
 * UnsupportedOperationException if called.
 */
public Iterator<E> iterator() {
    return Collections.unmodifiableList(elements).iterator();
}
~~~

Do not force clients to call `remove()` and catch `UnsupportedOperationException` to probe whether the iterator supports removal. Doing so turns an API limitation into exception-driven control flow and obscures code intent. Document the capability up front and choose the right collection/view type from the start.

## 6. Impact of Multiple Iterators and Collection Changes

Each call to `iterator()` typically creates separate traversal state, yet iterators may still share underlying data. If one iterator supports removal and deletes an element, other active iterators may become invalid.

Under a fail-fast policy, the collection maintains a structural modification counter. Each iterator records the counter at creation and checks it during traversal operations. When an iterator performs its own removal, it updates its expected version; when another operation modifies structure, the versions no longer match.

Fail-fast is a best-effort bug-detection mechanism, not a synchronization mechanism. It does not make the collection thread-safe across multiple threads. If multiple threads need to traverse and update concurrently, choose a concurrent collection with a matching contract, use snapshots, or guard operations with the same synchronization mechanism.

For read-only iterators, also distinguish two policies:

- The iterator only blocks removal through the iterator itself; the collection can still be updated through other APIs.
- The iterator traverses a snapshot; data observed during traversal does not change with the original collection.

Documentation should state which case applies. Otherwise, clients may mistakenly assume "read-only" means "data cannot change during traversal."

## 7. Testing Both Choices

The test suite must verify the published contract, not just confirm that the collection returns the expected elements.

For an iterator supporting removal, test:

- Deleting the exact element returned most recently by `next()`.
- Calling `remove()` before `next()` throws `IllegalStateException`.
- Calling `remove()` twice in a row without a new `next()` throws `IllegalStateException`.
- After removing the first or middle element, the next element is not skipped.
- External structural modifications are detected according to the published fail-fast policy.
- Two new iterators have independent cursor state.

For a read-only iterator, test:

- All elements can be traversed in the expected order.
- `remove()` throws `UnsupportedOperationException`.
- If using an unmodifiable view, updates to the underlying collection behave as documented.
- If using a snapshot, updating the underlying collection after capture does not change the data traversed by the snapshot.

JUnit 5 example for both contracts:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class CustomSequenceTest {
    @Test
    void mutableIteratorRemovesLastReturnedElement() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(10);
        sequence.add(20);
        sequence.add(30);

        Iterator<Integer> iterator = sequence.iterator();

        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        iterator.remove();

        assertEquals(2, sequence.size());
        assertEquals(30, iterator.next());
    }

    @Test
    void mutableIteratorRejectsRemoveBeforeNext() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(1);

        Iterator<Integer> iterator = sequence.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void mutableIteratorRejectsSecondRemove() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(1);

        Iterator<Integer> iterator = sequence.iterator();
        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        TaskSequence<Integer> sequence = new TaskSequence<>();
        sequence.add(1);
        sequence.add(2);

        Iterator<Integer> iterator = sequence.iterator();
        assertEquals(1, iterator.next());

        sequence.add(3);

        assertThrows(
            java.util.ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void readOnlyIteratorRejectsRemove() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3)
        );
        Iterator<Integer> iterator =
            Collections.unmodifiableList(values).iterator();

        assertEquals(1, iterator.next());

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

These tests show that two different policies can both be implemented properly. In real projects, add tests for an empty iterator, a single-element collection, consecutive removals of matching elements, and any update scenarios published by the API.

## 8. Decision Process

Before finalizing a custom collection, answer the following questions:

1. Do clients need to remove elements right during traversal?
2. Can removing an element be performed safely by the iterator itself?
3. If removable, can the iterator accurately identify the last returned element and adjust its cursor?
4. If not removable, does the API clearly document `UnsupportedOperationException`?
5. Does the collection provide separate mutating methods that require permission or business checks before deletion?
6. Is the iterator a view of live data or a point-in-time snapshot?
7. Are multiple concurrent iterators and collection modifications handled under a clear policy?
8. Does the test suite verify both supported capabilities and exceptions for unsupported operations?

Support `remove()` when in-traversal deletion is useful and traversal state can be guaranteed accurately. Publish a read-only iterator when the collection must control updates or traversal should only supply data. Whichever option you choose, an explicit contract helps clients use the collection properly and keeps the implementation testable against its promises.
