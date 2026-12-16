# remove(): Optional Operation on the Most Recently Returned Element

In Java, `Iterator<E>` lets you traverse a collection via `hasNext()` and `next()`. The `remove()` method adds the ability to delete the element currently being traversed from the underlying collection. This is an **optional operation**: an iterator may support removal, or it may reject this operation with `UnsupportedOperationException`.

The core of the contract is that `remove()` only affects the element most recently returned by `next()`, and each successful `next()` call allows at most one removal. Understanding this condition helps avoid state errors, errors from modifying a collection during traversal, and false assumptions about all iterator types.

## 1. Meaning of Optional Operation

`Iterator<E>` defines `remove()` to remove from the underlying collection the element most recently returned by the iterator. The method takes no parameters because the iterator already knows exactly which element was just traversed.

For example, when traversing the list `[ "An", "Bình", "Chi" ]` and calling `next()` to receive `"Bình"`, calling `remove()` deletes that exact element at the position just visited. If the list has two equal elements, the iterator still removes the occurrence it just returned, rather than arbitrarily searching for and deleting an equal value at another position.

“Optional” means the `Iterator` contract does not require every implementation to support removal. Several common situations:

- `ArrayList` and `LinkedList` support removing elements through their iterators.
- Iterators obtained from unmodifiable collections, such as `Collections.unmodifiableList(...)` or immutable lists created with `List.of(...)`, do not support removal.
- A custom iterator may provide read-only access and deliberately reject the removal operation.

In modern Java APIs, `Iterator.remove()` has a default method that throws `UnsupportedOperationException`. An iterator class can override this method if it wants to support removal. Therefore, merely seeing the `remove()` method on the `Iterator` type does not mean a specific iterator object can definitely delete elements.

## 2. The Contract for Calling remove()

The contract stipulates three key points:

1. `next()` must be called successfully before calling `remove()`.
2. After a successful `remove()` call, `remove()` must not be called again until another successful `next()` call occurs.
3. `remove()` removes the element most recently returned by `next()`.

Calling `hasNext()` does not change the element that `remove()` references. Therefore, you can call `hasNext()` once or multiple times between `next()` and `remove()` and still remove the exact element just received.

### Valid and Invalid States

| State before call | Operation | Result per contract |
|---|---|---|
| Newly created iterator, `next()` not called yet | `remove()` | Throws `IllegalStateException` |
| `next()` just returned element A | `remove()` | Removes A if iterator supports it |
| After removing A successfully | Calling `remove()` again | Throws `IllegalStateException` |
| After removing A, calling `next()` and receiving B | `remove()` | Removes B if iterator supports it |
| After `next()` | Calling `hasNext()` multiple times then `remove()` | Still removes the element just returned by `next()` |

The removable state can be visualized as follows:

~~~text
New iterator
    |
    | successful next()
    v
Has a valid element to remove
    |
    | successful remove()
    v
No valid element left to remove
    |
    | successful next()
    v
Has a valid element to remove
~~~

Each successful `next()` updates the removal target to the latest element. `hasNext()` only checks whether elements remain; it does not consume an element and does not alter the permission to call `remove()`.

### Distinguishing the Exceptions

| Exception | Typical cause |
|---|---|
| `IllegalStateException` | Calling `remove()` before a successful `next()` call, or calling it again after removal without a new successful `next()` call. |
| `UnsupportedOperationException` | The iterator does not support the remove operation. |
| `ConcurrentModificationException` | A fail-fast iterator detects that the collection was structurally modified externally during traversal. |
| `NoSuchElementException` | Calling `next()` when the iterator has no elements left. |

`IllegalStateException` describes an invalid order of operations on the iterator. `UnsupportedOperationException` describes a capability the implementation does not provide. These two errors have different meanings: an iterator that supports removal can still throw `IllegalStateException` if called at the wrong time.

## 3. Using Iterator.remove() for Safe Removal During Traversal

The following example removes names starting with the letter N from an `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

public class RemoveWhileIterating {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            Arrays.asList("An", "Nam", "Minh", "Ngọc")
        );

        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            String name = iterator.next();

            if (name.startsWith("N")) {
                iterator.remove();
            }
        }

        System.out.println(names); // [An, Minh]
    }
}
~~~

The loop executes in order:

1. `hasNext()` confirms an element remains.
2. `next()` returns the current element and records that element as a removable target.
3. If the element satisfies the condition, `remove()` asks the iterator to delete the exact element just returned.
4. The iterator updates its internal state so the next iteration continues at the right position.

For an array-backed list, deleting an element shifts subsequent elements left. The collection's iterator is responsible for adjusting the cursor so it does not skip the next element. The client does not need to decrement indices or recalculate positions manually.

### Why Not Call remove Directly on the Collection?

The following snippet can cause an error when traversing an `ArrayList`:

~~~java
for (String name : names) {
    if (name.startsWith("N")) {
        names.remove(name);
    }
}
~~~

The for-each loop uses an iterator underneath. The statement `names.remove(name)` mutates the collection structure directly while the hidden iterator still holds the old traversal state. With a fail-fast iterator like `ArrayList`'s, the next operation typically detects the change and throws `ConcurrentModificationException`.

Use an explicit iterator when conditional removal during traversal is needed:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("N")) {
        iterator.remove();
    }
}
~~~

If you only need to remove all elements matching a simple condition, `Collection.removeIf()` is also a clean option:

~~~java
names.removeIf(name -> name.startsWith("N"));
~~~

`removeIf()` has existed since Java 8. This method may also be unsupported by unmodifiable collections. Choose the expression that fits: use `Iterator.remove()` when logic requires step-by-step operations during traversal or when working directly with an iterator; use `removeIf()` when the removal condition can be expressed concisely with a predicate.

## 4. Implementing remove() in a Custom Iterator

When building an iterator for a linear list yourself, you need to store the position of the most recently returned element. A common approach uses two variables:

- `cursor`: the position to be read on the next `next()` call.
- `lastReturned`: the most recently returned position; a negative value indicates there is currently no valid element to remove.

The following example demonstrates how to implement this on a `List<E>` that supports removal:

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class RemovableListIterator<E> implements Iterator<E> {
    private final List<E> items;
    private int cursor;
    private int lastReturned = -1;

    RemovableListIterator(List<E> items) {
        this.items = items;
    }

    @Override
    public boolean hasNext() {
        return cursor < items.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        lastReturned = cursor;
        return items.get(cursor++);
    }

    @Override
    public void remove() {
        if (lastReturned < 0) {
            throw new IllegalStateException(
                "Must call next() and not have called remove() on that element yet."
            );
        }

        items.remove(lastReturned);

        // Subsequent elements shift left by one position.
        cursor = lastReturned;

        // Invalidate removal permission until the next successful next() call.
        lastReturned = -1;
    }
}
~~~

Suppose the initial list is `[10, 20, 30]`:

| Operation | cursor before | lastReturned before | Result | State after |
|---|---:|---:|---|---|
| Create iterator | 0 | -1 | Not traversed yet | cursor = 0, lastReturned = -1 |
| `next()` | 0 | -1 | Returns 10 | cursor = 1, lastReturned = 0 |
| `remove()` | 1 | 0 | Removes 10 | List has [20, 30], cursor = 0, lastReturned = -1 |
| `next()` | 0 | -1 | Returns 20 | cursor = 1, lastReturned = 0 |
| `next()` | 1 | 0 | Returns 30 | cursor = 2, lastReturned = 1 |
| `remove()` | 2 | 1 | Removes 30 | List has [20], cursor = 1, lastReturned = -1 |

The update line `cursor = lastReturned` is crucial. When removing the element at the most recently returned position, subsequent elements shift left. Leaving the old cursor unchanged can cause the next `next()` call to skip the element that shifted into that slot.

Setting `lastReturned = -1` after removal ensures the same element cannot be deleted twice. A new successful `next()` call resets `lastReturned`.

This is a simplified example to explain the contract and cursor adjustment. It assumes the backing list supports `remove(index)` and is not structurally modified externally while the iterator is active. A production implementation needs to define a collection modification policy; if choosing fail-fast, store and check a structural version count like standard collection iterators do.

## 5. Iterators That Do Not Support Removal

Clients should anticipate that `remove()` may not be supported. Do not test by calling it and catching errors to probe capability in the main control flow; understand the contract of the collection or iterator your program uses.

For example, the iterator of a read-only list forbids removal:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

public class UnsupportedRemoveExample {
    public static void main(String[] args) {
        List<Integer> readOnly = Collections.unmodifiableList(
            Arrays.asList(1, 2, 3)
        );

        Iterator<Integer> iterator = readOnly.iterator();

        System.out.println(iterator.next()); // 1
        iterator.remove(); // UnsupportedOperationException
    }
}
~~~

Calling `next()` can still read data. Only the mutating operation is rejected. This demonstrates the separation between traversal capability and collection modification capability.

If an API accepts an arbitrary `Iterable<E>` or `Iterator<E>`, it should not silently assume removal is possible. If the feature strictly requires deletion, state that requirement in the API contract, or require a modifiable collection and validate this policy where the iterator is created.

## 6. Relationship with ListIterator

`ListIterator<E>` extends `Iterator<E>` for lists and supports bidirectional traversal. Besides `next()`, it has `previous()`; besides `remove()`, it provides `add()` and `set()`.

With `ListIterator`, `remove()` deletes the element most recently returned by `next()` or `previous()`. It can still only be called once after each successful `next()` or `previous()` call. After calling `remove()` or `add()`, `set()` cannot be called until the next valid traversal step per the `ListIterator` contract.

Example:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

public class ListIteratorRemoveExample {
    public static void main(String[] args) {
        List<String> tasks = new ArrayList<>(
            Arrays.asList("Read", "Postpone", "Write", "Postpone")
        );

        ListIterator<String> iterator = tasks.listIterator();

        while (iterator.hasNext()) {
            String task = iterator.next();

            if (task.equals("Postpone")) {
                iterator.remove();
            }
        }

        System.out.println(tasks); // [Read, Write]
    }
}
~~~

When only forward traversal is needed, `Iterator` suffices. Use `ListIterator` when backward traversal is needed or when elements must be added or replaced according to the list contract. Even with extra operations, the rule of removing the most recently traversed element still applies.

## 7. External Collection Modification and Concurrent Traversal

`Iterator.remove()` is the way to ask the iterator to perform deletion within the current traversal. It does not make the collection safe for multiple threads, nor does it allow another thread to modify the collection arbitrarily while the iterator is active.

The `Iterator` contract specifies undefined behavior if the underlying collection is modified during traversal in any way other than through operations performed via the iterator, unless the specific implementation defines a different policy. Some fail-fast iterators detect structural changes and throw `ConcurrentModificationException`. This is a best-effort bug-detection mechanism, not a synchronization guarantee and not a mandatory outcome for all iterators.

With multiple threads, choose an appropriate concurrent collection, use snapshots, or synchronize both traversal and updates according to the collection's contract. Do not use `ConcurrentModificationException` as a thread coordination mechanism.

## 8. Testing the remove() Contract

Tests must cover both removal capability and invalid states. With JUnit 5, you can test the following key cases:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class IteratorRemoveTest {
    @Test
    void removesTheMostRecentlyReturnedElement() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(10, 20, 30)
        );
        Iterator<Integer> iterator = values.iterator();

        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList(10, 30), values);
    }

    @Test
    void removeBeforeNextIsIllegal() {
        Iterator<Integer> iterator = new ArrayList<>(
            Arrays.asList(1, 2)
        ).iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void cannotRemoveTwiceAfterOneNext() {
        Iterator<Integer> iterator = new ArrayList<>(
            Arrays.asList(1, 2)
        ).iterator();

        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void hasNextDoesNotInvalidateTheLastReturnedElement() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        assertEquals(1, iterator.next());
        assertTrue(iterator.hasNext());
        iterator.remove();

        assertEquals(Arrays.asList(2), values);
    }

    @Test
    void unmodifiableCollectionRejectsRemove() {
        List<Integer> values = Collections.unmodifiableList(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        iterator.next();

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

The tests above confirm that:

- The removed element is the most recently returned element, even when `next()` has been called multiple times.
- You cannot remove before the first successful `next()` call.
- You cannot remove twice for a single retrieval.
- `hasNext()` does not revoke permission to remove the most recently returned element.
- Unmodifiable collections reject removal with `UnsupportedOperationException`.

When testing a custom iterator, add test cases for cursor position after removing the first, middle, and last elements of the list; consecutive removals of matching elements; and behavior when the backing collection does not support removal. If implemented as fail-fast, separately test external structural modifications per the iterator's published policy.

## 9. Checklist for Using remove()

Before calling or implementing `Iterator.remove()`, verify:

1. Does the specific iterator support removal, or could it throw `UnsupportedOperationException`?
2. Has there been a successful `next()` call without already removing that element?
3. Is the element to be removed truly the most recently returned element?
4. If traversing a linear collection, is the cursor adjusted after an element is deleted?
5. Is the collection modified externally while the iterator is active?
6. If multiple threads are involved, is the synchronization or snapshot policy appropriate for the collection?
7. Do tests cover `IllegalStateException`, `UnsupportedOperationException`, and boundary cases?

`remove()` allows an iterator to coordinate traversal and deletion through a consistent contract. When the client respects the rule “one removal after one successful next()”, and the implementation properly manages the last returned element, removing during iteration preserves both the order and state of the traversal.
