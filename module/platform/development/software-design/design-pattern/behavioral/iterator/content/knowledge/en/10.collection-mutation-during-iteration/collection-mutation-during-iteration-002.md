# Removing with Iterator.remove() According to Iterator State

When you need to remove elements while traversing a collection, use `Iterator.remove()` if the iterator supports this operation. The `remove()` method deletes **the element returned by the most recent call to `next()`**. Only one `remove()` call is permitted per call to `next()`; calling `remove()` before `next()` or calling it twice in a row without a new `next()` throws `IllegalStateException`.

This state rule helps the iterator preserve its traversal position after an element is deleted. For array-based lists, if the most recently returned element precedes the cursor, the cursor must step back by one position because subsequent elements have shifted left. A custom iterator must track the most recently returned element and update both the cursor and the structural-modification check state.

## Objectives

After this lesson, you can:

- Explain accurately which element `Iterator.remove()` deletes.
- Identify valid and invalid states for calling `remove()`.
- Remove elements safely inside a `while` loop using an iterator.
- Explain why modifying a collection directly inside an enhanced `for` loop often causes `ConcurrentModificationException`.
- Implement `remove()` for a custom iterator using `cursor`, `lastReturned`, and `expectedModCount`.
- Test removing the first, middle, last, and consecutive elements as well as invalid state cases.

## The Contract of Iterator.remove()

`Iterator<E>` defines `remove()` as an optional operation. When supported, it removes the last element returned by the iterator. The method takes no arguments because the iterator already knows which element was just traversed.

| Iterator state | Calling `remove()` | Result |
|---|---|---|
| Newly created, `next()` not called yet | Invalid | `IllegalStateException` |
| `next()` called once | Valid if supported by the implementation | Removes the element just returned by `next()` |
| `remove()` already called after `next()` | Invalid without a new `next()` | `IllegalStateException` |
| `hasNext()` called after `next()` without removing | Still valid | `hasNext()` does not consume an element; `remove()` still removes the just-returned element |
| `next()` called again | Valid | The new element becomes eligible for removal |
| Iterator does not support removal | Unsupported | `UnsupportedOperationException` |

A valid sequence of operations:

```text
iterator() -> next() -> remove() -> next() -> remove()
```

Some invalid sequences:

```text
iterator() -> remove()                 // IllegalStateException
iterator() -> next() -> remove() -> remove() // IllegalStateException
```

Note that `remove()` deletes the exact element the iterator just returned, not the element that `next()` will return next. If the collection contains duplicate values, the iterator still deletes the exact element at the traversed position rather than searching for another element simply because it has an equal value.

## Removing Elements While Traversing with an Iterator

The following example removes even numbers from an `ArrayList`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<Integer> values = new ArrayList<>(List.of(1, 2, 4, 5, 6, 7));
Iterator<Integer> iterator = values.iterator();

while (iterator.hasNext()) {
    Integer value = iterator.next();
    if (value % 2 == 0) {
        iterator.remove();
    }
}

System.out.println(values); // [1, 5, 7]
```

The iterator both controls element retrieval and informs the underlying collection that the just-returned element should be removed. The implementation can adjust the cursor and structural modification counter so the traversal can continue validly.

Do not remove directly through the collection inside an enhanced `for` loop:

```java
for (Integer value : values) {
    if (value % 2 == 0) {
        values.remove(value); // May cause the hidden iterator to fail-fast.
    }
}
```

An enhanced `for` loop over an `Iterable` uses a compiler-generated iterator, but the loop body has no reference to that iterator. Calling `values.remove(value)` modifies the collection outside the active iterator. With `ArrayList`'s fail-fast iterator, the next traversal operation typically throws `ConcurrentModificationException`. Do not rely on the exception occurring on a specific line because fail-fast is only a best-effort detection mechanism.

If you only need to remove elements matching a simple condition and the collection supports it, `removeIf` is a clear choice:

```java
values.removeIf(value -> value % 2 == 0);
```

Use an iterator loop when you need to perform additional per-element logic, control when removal occurs, or build a specific traversal algorithm. `removeIf` fits when the removal condition can be expressed directly as a `Predicate`.

## Why Must an Iterator Remember the Last Returned Element?

To perform `remove()`, the iterator must know which element was returned most recently. A common implementation maintains two state fields:

- `cursor`: the position that the next `next()` call will read.
- `lastReturned`: the index or node returned by the most recent `next()` call; a sentinel value like `-1` or `null` indicates there is currently no valid element eligible for removal.

With an array-based list, suppose the data is `[A, B, C, D]` and the cursor starts at `0`:

```text
Initial:       [A] [B] [C] [D]
cursor = 0, lastReturned = -1

After next():  [A] [B] [C] [D]
                   ^
cursor = 1, lastReturned = 0

After remove(): [B] [C] [D]
                ^
cursor = 0, lastReturned = -1
```

When `A` is removed, subsequent elements shift left. The cursor must move back from `1` to `0` so the next `next()` returns `B` instead of skipping `B`. `lastReturned` is reset to an invalid state to prevent removing the same element twice.

If the last returned element was at the final position before the cursor, the adjustment rule remains the same: after removing that element, the cursor is decremented by one. This is why the implementation must update the cursor after a removal operation.

## Implementing a Custom Collection with Iterator.remove()

The example below creates `MutableSequence<E>` backed by `ArrayList<E>`. The collection provides a new `iterator()` for each traversal. The custom iterator tracks `cursor`, `lastReturned`, and `expectedModCount`; when the iterator itself removes an element, it updates the cursor and resynchronizes the expected counter.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class MutableSequence<E> implements Iterable<E> {
    private final ArrayList<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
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

In this example:

1. When the iterator is created, `cursor` is `0`, `lastReturned` is `-1`, and `expectedModCount` receives the collection's current value.
2. `next()` checks whether elements remain, records the index being read in `lastReturned`, and then increments `cursor`.
3. `remove()` runs only when `lastReturned >= 0`; otherwise, it throws `IllegalStateException`.
4. After removal, `cursor` moves back one position because subsequent elements shifted left.
5. `lastReturned` is reset to `-1`, so `remove()` cannot be called again for the same `next()`.
6. The collection increments `modCount`, and the iterator updates `expectedModCount` to continue the traversal validly.

This iterator does not allow clients to remove via `elements.remove(...)` directly because `elements` is a private field. Clients can only remove the just-traversed element through `Iterator.remove()`. If a client calls `MutableSequence.add()` while an iterator is active, the counter changes and the iterator throws `ConcurrentModificationException` on its next operation.

## Testing remove() State with JUnit 5

Tests should focus on the "one remove per next" rule and on ensuring the cursor continues at the right element after removal:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class MutableSequenceTest {
    private MutableSequence<String> sequence(String... values) {
        MutableSequence<String> result = new MutableSequence<>();
        for (String value : values) {
            result.add(value);
        }
        return result;
    }

    private List<String> contents(MutableSequence<String> sequence) {
        List<String> result = new ArrayList<>();
        for (String value : sequence) {
            result.add(value);
        }
        return result;
    }

    @Test
    void removeBeforeNextIsIllegal() {
        Iterator<String> iterator = sequence("A").iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void removeCanBeCalledOnlyOnceAfterNext() {
        Iterator<String> iterator = sequence("A", "B").iterator();
        assertEquals("A", iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void removeDeletesLastReturnedElementAndContinuesAtNext() {
        MutableSequence<String> values = sequence("A", "B", "C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(List.of("A", "C"), contents(values));
    }

    @Test
    void adjacentMatchesCanBeRemovedWithoutSkipping() {
        MutableSequence<Integer> values = new MutableSequence<>();
        for (int value : List.of(2, 4, 5, 6, 7, 8)) {
            values.add(value);
        }

        Iterator<Integer> iterator = values.iterator();
        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        List<Integer> remaining = new ArrayList<>();
        values.forEach(remaining::add);
        assertEquals(List.of(5, 7), remaining);
    }

    @Test
    void hasNextDoesNotInvalidateRemoveEligibility() {
        Iterator<String> iterator = sequence("A", "B").iterator();
        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        iterator.remove();

        assertEquals("B", iterator.next());
    }

    @Test
    void externalStructuralChangeTriggersFailFastCheck() {
        MutableSequence<String> values = sequence("A", "B");
        Iterator<String> iterator = values.iterator();
        values.add("C");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void exhaustedIteratorRejectsNext() {
        Iterator<String> iterator = sequence("A").iterator();
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());

        assertThrows(java.util.NoSuchElementException.class, iterator::next);
    }
}
```

The tests confirm that `remove()` cannot run before `next()`, cannot delete the same element repeatedly, does not skip elements after removal, and remains valid if the client calls `hasNext()` between `next()` and `remove()`. The external structural modification test verifies the fail-fast policy of the custom collection.

## Cases to Watch Out For

- **Iterator does not support removal:** `remove()` throws `UnsupportedOperationException`. Do not assume every iterator can mutate the collection.
- **Removing after the final `next()`:** still valid if the iterator supports removal; `hasNext()` returning `false` does not revoke the right to remove the just-returned element.
- **Duplicate values:** `remove()` deletes the element at the just-traversed position rather than searching for the first equal element in the collection.
- **`null` elements:** an iterator can still remove a node or position containing `null`; valid state is determined by `lastReturned`, not by the element's value.
- **External collection modification:** can cause the iterator to fail-fast. Do not mix direct collection removals with an active iterator.
- **Multiple threads:** fail-fast is not a locking mechanism. Synchronization or concurrent structures must be designed separately.
- **Removing consecutive elements:** after each `remove()`, the cursor must be adjusted so the element shifted into the current position is still examined on the next `next()`.

## Key Takeaways

`Iterator.remove()` removes the element returned by the most recent `next()` and may be called only once per `next()`. A custom iterator must track the last returned element, validate state before deleting, adjust the cursor after the collection shrinks, and update its own modification counter. Using `Iterator.remove()` inside a `while` loop performs safe removal according to the iterator contract; removing directly from the collection inside an enhanced `for` loop can cause the hidden iterator to fail-fast.
