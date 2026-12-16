# Designing modCount for Structural Modifications of a Custom Collection

## Learning Objectives

After this lesson, you will be able to:

- Explain how `modCount` is used to detect structural modifications in a collection.
- Distinguish structural modifications from value modifications that do not alter structure.
- Decide which operations must increment `modCount` and which must not.
- Design an iterator that stores `expectedModCount` and validates traversal integrity.
- Allow an iterator to remove elements itself while resynchronizing the modification version.
- Understand that fail-fast is only a best-effort bug-detection mechanism, not thread synchronization.
- Test external modifications, no-op operations, and edge cases.

## Why Does a Collection Need to Track Structural Modifications?

An iterator typically stores traversal state such as the next element index, a reference to the current node, or a stack of nodes to visit. That state is constructed based on the collection's structure at a specific point in time.

Suppose a list iterator is at index 2. If other code deletes the element at index 0, subsequent elements shift left by one position. Index 2 may now point to a different element than intended. If other code inserts elements or alters a tree's structure, the traversal state may likewise become invalid.

A custom collection can detect some of these situations using a structural modification version counter, commonly named `modCount` (modification count). Each iterator records the counter value when created. Before performing a significant traversal step, the iterator compares the current version with its recorded version. If they differ, the iterator throws `ConcurrentModificationException`.

```mermaid
sequenceDiagram
    participant C as Collection
    participant I as Iterator
    participant X as Other client
    I->>C: read modCount = 4 on creation
    X->>C: add(element)
    C->>C: update structure and modCount = 5
    I->>C: next()
    I->>I: compare expectedModCount=4 with modCount=5
    I-->>X: ConcurrentModificationException
```

`modCount` does not prevent the collection from being modified. It only helps the iterator recognize that its initial structural assumptions may no longer hold.

## What Is a Structural Modification?

A structural modification is an operation that changes the logical structure on which the iterator relies for traversal. For a dynamic array-backed list, operations typically considered structural modifications include:

- Adding elements, changing the count or positions of elements.
- Removing elements, changing the count or shifting elements.
- Clearing the entire list when the list is non-empty.
- Inserting a range of elements or removing a range of elements.
- Sorting or reversing order if the collection's design treats traversal order as part of the structure the iterator tracks.

Conversely, replacing a value at an existing position normally does not alter structure:

```java
list.set(index, newValue);
```

If the logical count and positions remain unchanged, the iterator can continue. Depending on the contract, the iterator may observe the new value if it has not yet read that position.

Exact classification depends on the collection. For a list, `set` is typically non-structural. For a search tree, changing a node's key can break tree ordering, so it must be treated as a structural modification or performed via deletion and re-insertion. For a heap, changing an element's priority can violate the heap invariant even though the element count is unchanged.

### Decision Table for a Custom List

| Operation | Structural modification? | Increment `modCount`? | Reason |
|---|---:|---:|---|
| `add(element)` | Yes | Yes | Element count increases and the new element appears in traversal order. |
| `add(index, element)` | Yes | Yes | Element is inserted and subsequent elements shift positions. |
| `remove(index)` | Yes | Yes | Element disappears and subsequent elements shift positions. |
| `clear()` on a non-empty list | Yes | Yes | All elements are removed. |
| `clear()` on an empty list | No | No | Logical state does not change. |
| `set(index, value)` | Usually no | No | Only replaces value at an existing position. |
| `ensureCapacity(n)` | No | No | Only changes backing array, not the logical element sequence. |
| `trimToSize()` | No | No | Only shrinks reserved space, not content or order. |
| `remove(value)` when not found | No | No | Collection does not change. |
| `sort()` or `reverse()` | Per contract | Usually yes if order is traversal structure | Element order changes; an iterator following old positions may no longer be valid. |

Do not mechanically increment `modCount` for every setter call. Incrementing when no structural change occurs can unnecessarily invalidate iterators. Conversely, forgetting to increment when structure actually changes can allow an iterator to continue with corrupt state.

## Rules for Updating modCount

A straightforward design typically follows these principles:

1. `modCount` belongs to the collection, not the iterator.
2. Every operation that changes the logical structure must update `modCount`.
3. Operations that do not alter structure do not increment the counter.
4. Failed operations or no-ops should not increment the counter if collection state does not change.
5. Every modification path must go through the collection's state-management methods, avoiding internal array or node mutations that forget to update the counter.
6. The iterator records a copy of the counter value upon creation and compares it against the current counter.

Typically, `modCount` is an `int` field. This is a familiar convention in Java collections, though not an absolute unique counter: it can wrap around after a very large number of modifications. Fail-fast is inherently best-effort and must not be used as a correctness guarantee. If a design needs a wider version counter, `long` can be chosen, though that still does not turn the counter into a thread synchronization mechanism.

### Incrementing Once per Logical Operation

For a single-element add operation, increment the counter once after the change succeeds. For a batch operation like `addAll`, increment once if the overall operation changes the structure. What matters is that the iterator only needs to know the version changed, not precisely how many elements were added.

If a batch operation can fail mid-way, clearly define the API's atomicity. If the collection has partially changed before throwing an exception, the counter must reflect that the structure changed. A controllable design pattern is preparing data and required allocations first, then applying the update in a commit step and incrementing `modCount`.

## expectedModCount in the Iterator

The iterator needs to store the version it observed when created. The conventional name is `expectedModCount`:

```java
private int expectedModCount = modCount;

private void checkForComodification() {
    if (expectedModCount != modCount) {
        throw new ConcurrentModificationException();
    }
}
```

When `next()` is called, the iterator checks the version before reading an element. If the version has changed, it stops immediately instead of continuing based on a stale cursor.

You can also check in `hasNext()` to detect changes earlier. However, the fail-fast contract does not require every implementation to throw an exception at the exact same method or moment. Some standard iterators only check in operations that advance state or perform modifications. Therefore, tests should rely on the contract of the custom collection rather than generalizing exception locations across all Java implementations.

### Why Check Before Reading?

Suppose a list contains `[A, B, C]`, the iterator has returned `A`, and the cursor is at 1. An external operation removes `A`, leaving `[B, C]`. If the iterator does not check the version, `next()` could return `C` and skip `B`. For a linked list, an old node reference might no longer belong to the list. For a tree, the traversal path stack might no longer reflect the current structure.

Fail-fast does not repair iterator state to adapt to changes. It signals that the client should stop and create a new iterator if it wants to traverse the current structure.

## Example: Custom List with modCount

The following example implements a simple array-backed list. It supports adding, removing by index, replacing values, and clearing. The fail-fast iterator maintains cursor, `lastReturned`, and `expectedModCount`.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class VersionedList<E> implements Iterable<E> {
    private Object[] elements = new Object[8];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public E get(int index) {
        checkElementIndex(index);
        return elementAt(index);
    }

    public void add(E value) {
        ensureCapacity(size + 1);
        elements[size++] = value;
        modCount++;
    }

    public E set(int index, E value) {
        checkElementIndex(index);
        E oldValue = elementAt(index);
        elements[index] = value;
        return oldValue;
    }

    public E removeAt(int index) {
        checkElementIndex(index);
        E oldValue = elementAt(index);
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null;
        modCount++;
        return oldValue;
    }

    public void clear() {
        if (size == 0) {
            return;
        }
        Arrays.fill(elements, 0, size, null);
        size = 0;
        modCount++;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity > elements.length) {
            int newCapacity = Math.max(minCapacity, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException(
                    "index=" + index + ", size=" + size
            );
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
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

                VersionedList.this.removeAt(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;
                expectedModCount = modCount;
            }
        };
    }
}
```

### Analysis of Key Points

- `add`, `removeAt`, and `clear` on a non-empty list change the structure and therefore increment `modCount`.
- `set` only replaces a value at an existing position, so it does not increment `modCount` under this example's contract.
- `ensureCapacity` may replace the backing array without altering the logical element sequence, so it does not increment `modCount`.
- Each iterator captures its own `expectedModCount` on creation. Two iterators on the same list can share the same initial version while maintaining independent cursors.
- `hasNext()` and `next()` check the version before proceeding. If another client adds or removes an element, the iterator detects the version mismatch.
- `Iterator.remove()` uses the collection's removal method, then synchronizes `expectedModCount` with the new version. The cursor steps back to the removed position because subsequent elements shifted left.

This example is a pedagogical collection and does not handle maximum array limits or integer overflow when doubling capacity. Nor does it synchronize operations. Do not use this class for concurrent access without adding a thread-safety policy.

## Why Is an Iterator Allowed to Modify via Itself?

Fail-fast aims to detect structural modifications outside the iterator. If the iterator removes an element itself through `remove()`, it knows precisely what change occurred and can adjust its cursor and expected version.

Sequence when `Iterator.remove()` is called:

1. Check `expectedModCount == modCount` to ensure no external modification occurred.
2. Check that `lastReturned` is valid; if there was no corresponding `next()` or it was already removed, throw `IllegalStateException`.
3. Call the collection's removal method at index `lastReturned`.
4. Adjust the cursor so the element following the removed one is not skipped.
5. Reset `lastReturned` to disallow two consecutive removals.
6. Update `expectedModCount` to the new `modCount`.

Example:

```java
VersionedList<String> values = new VersionedList<>();
values.add("A");
values.add("B");
values.add("C");

Iterator<String> iterator = values.iterator();
while (iterator.hasNext()) {
    if (iterator.next().equals("B")) {
        iterator.remove();
    }
}
```

The result is `[A, C]`; the iterator does not skip `C` and does not throw `ConcurrentModificationException` on itself because it updated its expected version after self-removal.

If a collection does not support removal via iterator, `remove()` must throw `UnsupportedOperationException`. Never silently remove elements in a way that leaves the iterator unable to update its state.

## Which Operations Need to Increment modCount in Complex Collections?

When a collection has many APIs, concentrate counter increments at the points where actual structural changes occur.

### Lists with Bulk Add, Insert, and Remove

A list may provide `addAll`, `removeIf`, `retainAll`, or `clear`. Determine accurately when an operation actually alters the sequence:

- `addAll` with an empty input collection does not alter structure and does not increment the counter.
- `removeIf` finding no matching elements does not increment the counter.
- `retainAll` keeping all elements does not increment the counter.
- `clear` on an empty list does not increment the counter.
- A batch modifying multiple elements may increment the counter once after the modification succeeds.

If APIs update individual elements through different public methods, avoid double-incrementing the counter for a single logical operation due to nested calls. You can use internal methods that do not increment the counter themselves, letting the public method handle incrementing the version once.

### Search Trees, Heaps, and Linked Structures

For a search tree, adding or removing nodes alters links and can alter the iterator's traversal path. For a heap, adding or removing alters parent-child relationships. For a linked list, adding or removing nodes alters the link chain. All those operations must update the version.

If an iterator holds a stack of tree nodes, merely replacing a value without changing keys or links might not require incrementing the counter. However, if a key determining tree placement changes, the collection must restructure and increment the version.

Do not apply a one-size-fits-all definition of structural modification across every data structure. Identify the exact assumptions the iterator depends on, then increment the version whenever an operation invalidates those assumptions.

## Limitations of Fail-Fast: Best-Effort, Not Thread-Safety

A common misconception is that `modCount` guarantees detection of all modifications from other threads. That is false.

In an unsynchronized collection, `modCount` is typically a plain `int` field. If multiple threads read and write without a happens-before relationship, the program has a data race. The traversing thread might fail to observe changes in time; checking the version also does not lock the structure while `next()` reads data.

Java documentation describes fail-fast as best-effort. Do not write business logic relying on `ConcurrentModificationException` definitely occurring. This exception helps catch programming bugs early in normal scenarios; it does not replace:

- `synchronized` or `Lock` to protect shared data regions.
- Concurrent collections like `ConcurrentHashMap` or `CopyOnWriteArrayList` when their semantics fit.
- Snapshots or copies when needing to traverse a stable state.
- Immutable designs to avoid sharing mutable data.

### Making modCount volatile Does Not Synchronize

Declaring `volatile int modCount` can improve visibility of the version number, but it does not make updating `elements`, `size`, and `modCount` together an atomic operation. One thread can still read the array while another is shifting elements. `volatile` does not replace locks or a complete concurrent algorithm.

If a collection needs thread safety, design synchronization around the collection's full invariants. A version counter is only part of fail-fast design, not a standalone concurrency solution.

## Common modCount Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Incrementing `modCount` in every setter | Iterators get invalidated even though structure did not change. | Increment only when the change invalidates traversal assumptions. |
| Forgetting to increment on removal/insertion | Iterators may continue with a wrong cursor. | Centralize structural modification paths and update the counter there. |
| Incrementing on no-op operations | Iterators fail-fast unnecessarily. | Increment only if the collection actually changed. |
| Iterator does not store `expectedModCount` | Cannot compare creation-time version with current version. | Capture the value when creating the iterator. |
| Checking only once at creation | Subsequent changes go undetected. | Check before traversal or modification steps per contract. |
| Iterator self-removes without updating expected version | Next traversal step detects its own change and throws an exception. | Update `expectedModCount` after a valid removal. |
| Not adjusting cursor after removal | May skip the next element or repeat an element. | Recalculate cursor according to how elements shift. |
| Using `modCount` as a thread lock | Data races and inconsistent collection state remain. | Use synchronization or an appropriate concurrent collection. |
| Relying on the exception for business guarantees | Behavior depends on best-effort and timing. | Use synchronization contracts or snapshots with clear guarantees. |

## Testing modCount and Fail-Fast

Tests must verify both invalidation of the iterator and valid self-modification through the iterator.

| Case | Expected result in `VersionedList` |
|---|---|
| Create iterator then add element externally | `hasNext()` or `next()` detects change and throws `ConcurrentModificationException`. |
| Create iterator then remove element externally | Old iterator fails fast. |
| Create iterator then call `set` | Iterator remains valid because `set` does not increment `modCount`. |
| Create iterator then call `ensureCapacity` | Iterator remains valid because only backing array changed. |
| Remove element via `iterator.remove()` | Iterator updates expected version and continues properly. |
| Call `remove()` before `next()` | Throws `IllegalStateException`. |
| Call `remove()` twice consecutively | Second call throws `IllegalStateException`. |
| `clear()` on a non-empty list | Old iterator fails fast. |
| `clear()` on an empty list | Does not change version. |
| Two independently created iterators | Separate cursors; structural modification via first iterator causes second iterator to detect version mismatch. |
| `next()` after exhaustion | Throws `NoSuchElementException` if no prior structural modification occurred. |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class VersionedListTest {
    @Test
    void externalAddInvalidatesIterator() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();

        values.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void setDoesNotInvalidateIterator() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");
        Iterator<String> iterator = values.iterator();

        values.set(1, "B2");

        assertEquals("A", iterator.next());
        assertEquals("B2", iterator.next());
    }

    @Test
    void iteratorRemoveUpdatesExpectedModCount() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");
        values.add("C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(2, values.size());
    }

    @Test
    void removeCannotBeCalledTwiceWithoutNext() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();

        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void emptyClearDoesNotInvalidateIterator() {
        VersionedList<String> values = new VersionedList<>();
        Iterator<String> iterator = values.iterator();

        values.clear();

        assertEquals(false, iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nonEmptyClearInvalidatesIterator() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();

        values.clear();

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

These tests verify the illustrative class's contract on a single thread. Do not write a multi-threaded test requiring `ConcurrentModificationException` to always occur; that is not a guarantee of fail-fast. If you need to verify thread safety, test synchronization mechanisms or concurrent collections separately.

## Design Checklist Before Publishing a Custom Collection

Before publishing a collection with a fail-fast iterator, answer:

1. Which operations alter the structure that the iterator depends on?
2. Are in-place value replacements considered structural or not?
3. Do no-op operations leave `modCount` unchanged?
4. Do all add/remove/bulk-update paths update the counter consistently?
5. When does the iterator capture `expectedModCount`, and at which operations does it check?
6. How does an iterator self-modifying the collection update its expected version and cursor?
7. Does the contract explicitly state that fail-fast is best-effort and whether the collection is thread-safe?
8. Are empty cases, last element, consecutive removals, and multiple iterators tested?

## Conclusion

`modCount` is the collection's structural modification version. The collection increments the counter when an operation alters the element sequence or structure the iterator relies on; the iterator captures `expectedModCount` upon creation and checks it before proceeding. Modifications through the iterator itself can be accepted by adjusting the cursor and updating the expected version. Clearly distinguish structural modifications from value changes, avoid incrementing the counter on no-ops, and never treat fail-fast as a synchronization mechanism. `ConcurrentModificationException` aids best-effort detection of programming errors; thread safety must be solved with proper synchronization or suitable collections.
