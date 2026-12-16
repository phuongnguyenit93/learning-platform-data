# Choosing Modification Checkpoints by Custom Iterator Contract

A fail-fast iterator typically records a collection's structural modification milestone upon creation. On subsequent traversal or modification operations, the iterator can compare the current milestone with the saved one and throw `ConcurrentModificationException` if it detects that the collection was modified outside the iterator. When implementing a custom iterator, an important design question is **which operations should check**: `hasNext()`, `next()`, `remove()`, or all public operations.

There is no single checkpoint suitable for every iterator. Checking in `next()` protects where an element is actually retrieved; checking in `hasNext()` as well detects changes earlier, as soon as the client asks whether elements remain; checking in `remove()` protects the collection-mutating operation. Bidirectional iterators must also consider `previous()`, `add()`, and `set()`. Choose checkpoints according to the contract the collection intends to publish and apply them consistently.

## Objectives

After this lesson, you will be able to:

- Explain the roles of `modCount` and `expectedModCount` in fail-fast iterators.
- Compare modification checks in `hasNext()`, `next()`, and `remove()`.
- Choose check timing matching the behavior published by the API.
- Implement a custom iterator that checks for structural modifications while still allowing `Iterator.remove()`.
- Distinguish structural modifications from value modifications that do not alter structure.
- Write tests for change-detection timing and iterator state after self-removal.

## Collection Modification Milestone

A common fail-fast implementation has the collection maintain a structural modification counter, usually called `modCount`. When creating an iterator, the iterator captures that value into `expectedModCount`.

```text
Collection                         Iterator
----------                         --------
modCount = 4
                                   expectedModCount = 4

Collection adds an element
modCount = 5

Iterator calls a checked operation
                                   5 != 4
                                   throw ConcurrentModificationException
```

General workflow:

1. The collection increments `modCount` when a structural modification occurs, such as adding or removing an element.
2. `iterator()` creates an iterator and records `expectedModCount = modCount`.
3. At chosen checkpoints, the iterator compares the two values.
4. If they differ, the iterator throws `ConcurrentModificationException` before proceeding based on stale state.
5. If the iterator itself performs a supported structural modification, it updates `expectedModCount` to the new `modCount` to remain valid.

`modCount` is an implementation convention, not a required field in the `Iterator` interface. Another collection's iterator may use a version stamp, node state, snapshot, or custom mechanism. Regardless of the mechanism, the goal is to detect certain modifications outside the rules permitted for the traversal.

### Structural Modification vs. Value Modification

Not every data update invalidates an iterator. For an array-backed list such as `ArrayList`:

- Adding or removing elements changes the size and element positions, and is normally considered a structural modification.
- Replacing a value at an existing position via `set(index, value)` does not change the size, so it does not normally increment `modCount`.
- Updating internal state of an element object is also not a structural modification of the list.

The concept of structure depends on the collection. For a tree, adding or rotating nodes can alter the traversal structure. For a hash table, adding or removing entries can alter bucket structure. Clearly define which operations invalidate iterators in your custom collection.

## Choosing Whether to Check at hasNext()

`hasNext()` answers whether the iterator still has elements to return. This method does not fetch an element and should not advance the cursor. There are two common options.

**Checking in `hasNext()`:** before answering, the iterator verifies the collection has not been modified externally. If the collection has changed, the client receives CME immediately upon asking "are there more elements?". This fits when the contract wants every interaction with the iterator to detect changes early.

```java
@Override
public boolean hasNext() {
    checkForComodification();
    return cursor < elements.size();
}
```

**Not checking in `hasNext()`:** the method only computes based on existing state, leaving modification detection to `next()` or the next stateful operation. This choice exists in several JDK iterators. In that case, `hasNext()` may return a result before `next()` throws CME.

```java
@Override
public boolean hasNext() {
    return cursor < elements.size();
}
```

The two options have different observable behaviors:

| Situation | Check in `hasNext()` | Check only in `next()` |
|---|---|---|
| Collection modified before `hasNext()` call | May throw CME immediately at `hasNext()` | May return `true` or `false` based on state being read |
| Client only calls `hasNext()` and stops | Change can be detected | Change might go undetected in that pass |
| Client proceeds to call `next()` | CME was reported early or is checked again | CME is reported before fetching the element |
| Per-iteration cost | One extra version check | Fewer checks |

If the contract requires early detection on every interaction, check in `hasNext()` as well. If the goal is protecting the operation that actually reads elements and reducing check count, you may check only in `next()` and mutating operations. Whichever you choose, `next()` must still check before accessing an element with the old cursor.

## Checking at next()

`next()` is the most critical checkpoint because it consumes an element. The iterator must verify the version before accessing the collection or advancing the cursor. If the collection has structurally changed, the cursor or index may no longer point to the element the traversal intended to return.

```java
@Override
public E next() {
    checkForComodification();
    if (cursor >= elements.size()) {
        throw new NoSuchElementException();
    }

    lastReturned = cursor;
    return elements.get(cursor++);
}
```

Check order also affects which exception is observed. In the example, CME is checked before the end-of-elements condition. If the collection was modified and the cursor is also at the end, the operation reports CME rather than `NoSuchElementException`. This aligns with a fail-fast contract: the iterator has already been invalidated by structural modification. If a different order is desired, define it explicitly and apply it uniformly; do not let check order become accidental.

Do not check only once at iterator creation. Modifications can occur after creation and before any `next()` call. Checking at operations that use traversal state catches such cases.

## Checking at remove()

`Iterator.remove()` is an optional operation. When supported, it removes the element returned by the most recent `next()` call. Therefore, `remove()` must check two independent conditions:

1. The iterator has not been externally invalidated: compare `expectedModCount` with `modCount`.
2. State permits removal: `next()` has been called and `remove()` has not yet been called for that element.

```java
@Override
public void remove() {
    checkForComodification();
    if (lastReturned < 0) {
        throw new IllegalStateException();
    }

    elements.remove(lastReturned);
    if (lastReturned < cursor) {
        cursor--;
    }
    lastReturned = -1;
    modCount++;
    expectedModCount = modCount;
}
```

After removal, subsequent elements in the array shift left by one position, so `cursor` must decrement to avoid skipping the next element. The iterator must also update `expectedModCount` for the change it performed itself. Without that update, the next `next()` call would mistake the iterator's valid removal for an external modification and throw CME.

`remove()` must check the version before using `lastReturned`, because an external modification might have caused that index to point to a different element. Checking the version before checking removal state also reports CME when the iterator is already invalidated. If the iterator does not support removal, the implementation can let the default behavior throw `UnsupportedOperationException`.

## Checkpoints in ListIterator

With `ListIterator<E>`, the iterator adds backward traversal state and update operations. Consider the methods by their degree of structural dependence:

| Method | Needs version check? | Reason |
|---|---|---|
| `hasNext()` | Depends on chosen fail-fast contract | Only answers whether elements remain |
| `next()` | Yes | Reads element by advancing forward cursor |
| `hasPrevious()` | Depends on contract | Only answers whether preceding elements remain |
| `previous()` | Yes | Reads element by moving backward cursor |
| `nextIndex()` / `previousIndex()` | Depends on contract | Only returns an index without accessing an element; may opt for early detection |
| `remove()` | Yes | Modifies structure and relies on last returned element |
| `add(E)` | Yes | Inserts element at current cursor position |
| `set(E)` | Usually checks iterator state; version check depends on structure definition | Replaces last returned element's value, usually non-structural |

If the iterator chooses an "all public operations fail fast" policy, check in `hasNext()`, `hasPrevious()`, index methods, and update operations. If choosing selective checks, at minimum operations that read or modify elements using the cursor must verify the version before using internal state.

`set(E)` is typically a non-structural update because it does not alter element count or links. Still, it must verify that state permits `set()` per the `ListIterator` contract: there must be a valid most recent `next()` or `previous()` call, with no intervening `add()` or `remove()` revoking that update permission. Whether `modCount` increments depends on the collection's definition of structural modification.

## Custom Collection Example with an Explicit Check Policy

The following example implements `CheckedList<E>` backed by `ArrayList<E>`. The class policy is **checking for changes in `hasNext()`, `next()`, and `remove()`**. Thus, an external structural modification is detected even when the client only calls `hasNext()`. Replacing a value via `set()` does not increment `modCount` because size and element positions do not change.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class CheckedList<E> implements Iterable<E> {
    private final ArrayList<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public E set(int index, E element) {
        return elements.set(index, element);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<>() {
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
                    throw new IllegalStateException();
                }

                elements.remove(lastReturned);
                if (lastReturned < cursor) {
                    cursor--;
                }
                lastReturned = -1;
                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

Decisions reflected in the code:

- `add()` increments `modCount` because adding an element alters the structure.
- `set()` replaces a value at an existing position and therefore does not increment `modCount`.
- `iterator()` creates a new iterator with its own cursor and `expectedModCount`.
- `hasNext()`, `next()`, and `remove()` all call `checkForComodification()` before using traversal state.
- `remove()` updates `cursor`, removes `lastReturned`, increments `modCount`, and resynchronizes `expectedModCount`.
- `next()` throws `NoSuchElementException` when no elements remain; `remove()` throws `IllegalStateException` if there is no valid element to remove.

This is a fail-fast policy for an unsynchronized collection. `modCount` is not `volatile`, does not lock operations, and creates no happens-before relationship. The code is not safe for concurrent access from multiple threads. Fail-fast only helps detect certain external modifications on a best-effort basis.

## When to Check Where?

Choose a policy based on how clients will use the iterator:

| API Goal | Suitable checkpoints | Trade-offs |
|---|---|---|
| Want to detect changes on the very first interaction, including `hasNext()` | Every public method that can observe or mutate state | More version comparisons; predictable behavior and early detection |
| Only need to protect element retrieval and updates | `next()`, `previous()` if present, `remove()`, and `add()` | `hasNext()` may return a result before the change is detected |
| Read-only iterator | `next()`; `hasNext()` per contract | No need to check in `remove()` since operation is unsupported |
| Bidirectional mutable iterator | Cursor-using movement and mutation operations; index queries per policy | Requires more complex state management and version sync after valid modifications |

A useful rule is placing the check immediately before the first operation that depends on the assumption that structure has not changed. Do not wait until after reading or mutating an element to check. If the API documentation promises detecting changes on every iterator call, check query methods like `hasNext()` and `nextIndex()` as well.

Do not try to turn the timing of throwing CME into a precise timing guarantee. Fail-fast iterators are a best-effort error-detection mechanism. An application's contract should rely on locks, snapshots, or concurrent collections if concurrency safety is required.

## Testing Checkpoints with JUnit 5

The following tests verify `CheckedList`'s specific policy: external structural modifications are detected at `hasNext()`, `next()`, and `remove()`; non-structural value changes do not invalidate the iterator; and removing through the iterator itself still allows traversal to continue.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class CheckedListTest {
    private CheckedList<String> sample() {
        CheckedList<String> values = new CheckedList<>();
        values.add("A");
        values.add("B");
        values.add("C");
        return values;
    }

    @Test
    void hasNextDetectsExternalStructuralChange() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        values.add("D");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void nextDetectsExternalStructuralChange() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        values.add("D");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void removeDetectsExternalStructuralChangeBeforeChangingData() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());
        values.add("D");

        assertThrows(ConcurrentModificationException.class, iterator::remove);
        assertEquals(4, values.size());
    }

    @Test
    void iteratorRemoveUpdatesExpectedVersionAndContinues() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertEquals(2, values.size());
    }

    @Test
    void nonStructuralSetDoesNotInvalidateIterator() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        values.set(1, "B2");

        assertEquals("A", iterator.next());
        assertEquals("B2", iterator.next());
    }

    @Test
    void exhaustedIteratorStillThrowsNoSuchElementException() {
        CheckedList<String> values = new CheckedList<>();
        values.add("only");
        Iterator<String> iterator = values.iterator();

        assertEquals("only", iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Do not write multi-threaded tests solely expecting "thread A modifies, thread B must receive CME". Results depend on execution scheduling and fail-fast does not commit to detecting every race. If you need to test synchronization, verify the locking mechanism or concurrent collection contract with explicitly coordinated tests.

## Common Design Mistakes

- **Checking only upon iterator creation:** changes occurring after creation can still invalidate the old cursor.
- **Checking after reading an element:** the iterator may already have accessed the wrong position before detecting the change.
- **Inconsistency between `hasNext()` and `next()`:** a client might receive `true` and immediately hit CME on `next()`; this can be valid if the contract opts for selective checking, but it must be documented clearly.
- **Not checking in `remove()`:** the iterator might remove the wrong position after the collection was modified externally.
- **Not updating `expectedModCount` after a valid `remove()`:** the iterator invalidates itself.
- **Incrementing `modCount` on every `set()`:** unnecessarily treats non-structural value updates as structural modifications.
- **Treating CME as synchronization:** the modification counter does not lock data, does not guarantee visibility, and does not replace concurrent collections.
- **Tests depending on race timing:** flaky tests that easily confuse best-effort with an API guarantee.

## Key Takeaways

Modification checkpoints must match the custom iterator's contract. `next()` must verify the version before fetching an element; `remove()` must verify both the version and the last-returned element state, and must update `expectedModCount` after self-removal. `hasNext()` may check for earlier detection or skip checking if the contract chooses to detect at element-consuming operations. For `ListIterator`, apply the same principles to `previous()`, `add()`, and `set()`. Fail-fast is only best-effort detection, not a synchronization mechanism.
