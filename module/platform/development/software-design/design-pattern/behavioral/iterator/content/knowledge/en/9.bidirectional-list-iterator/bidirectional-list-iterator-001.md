# ListIterator Extends Iterator for Lists

`Iterator<E>` provides a unidirectional sequential traversal protocol: call `hasNext()` to check whether elements remain, then call `next()` to retrieve the next element. For `List<E>`, Java provides `ListIterator<E>`, which extends this protocol with backward traversal, index queries on both sides of the traversal position, and in-place list updates during iteration.

`ListIterator` is useful when an algorithm needs to traverse a list in both directions, insert an element at the current position, replace the element just read, or remove the element just returned. To use it correctly, you must understand that the iterator's cursor position is a gap between two elements and that each update operation has its own state rules.

After this lesson, you can:

- Explain the relationship between `ListIterator<E>` and `Iterator<E>`.
- Traverse forward and backward using `next()` and `previous()`.
- Interpret `nextIndex()` and `previousIndex()` relative to the cursor position.
- Use `add()`, `set()`, and `remove()` according to their contract.
- Choose the appropriate `Iterator` or `ListIterator` and test edge cases.

## 1. Relationship between `Iterator` and `ListIterator`

`ListIterator<E>` is a list-specific interface that extends `Iterator<E>`. Because it inherits from `Iterator<E>`, it has the forward traversal operations `hasNext()` and `next()`. It adds the following methods:

| Method | Role |
| --- | --- |
| `hasPrevious()` | Checks whether there is an element ahead when moving backward |
| `previous()` | Returns the element before the current position and moves the cursor back one step |
| `nextIndex()` | Returns the index that the next call to `next()` will retrieve |
| `previousIndex()` | Returns the index that the next call to `previous()` will retrieve |
| `add(E element)` | Inserts an element at the cursor position |
| `set(E element)` | Replaces the element most recently returned by `next()` or `previous()` |
| `remove()` | Removes the element most recently returned by `next()` or `previous()` |

A standard `Iterator` fits unidirectional loops across many collection types, including `Set` or `Queue`. `ListIterator` only makes sense for `List`, because lists have order and index-based positions. Classes such as `ArrayList` and `LinkedList` both provide `ListIterator`.

## 2. The iterator position is a gap between two elements

An iterator should not be understood as a pointer pointing directly at the last element read. It represents the boundary between the traversed part and the untraversed part. For the list `[A, B, C]`, there are four cursor positions:

```text
List:            [ A ]   [ B ]   [ C ]
Cursor position:   ^       ^       ^       ^
nextIndex():       0       1       2       3
previousIndex():  -1       0       1       2
```

If the cursor is at position `k`:

- `next()` returns the element at index `k`, then moves the cursor to `k + 1`.
- `previous()` moves the cursor to `k - 1`, then returns the element at that index.
- `nextIndex()` returns `k`.
- `previousIndex()` returns `k - 1`.

Therefore, valid cursor positions range from `0` to `size()`, inclusive. `nextIndex()` can equal `size()` when the cursor is at the end of the list; `previousIndex()` can equal `-1` when the cursor is at the beginning. These values describe the traversal position, not necessarily the index of an existing element.

`hasNext()` and `hasPrevious()` only check whether movement is possible. They do not move the cursor. Calling `next()` and then `previous()` immediately afterward returns the same element if the list has not been modified in between; the two operations move the cursor forward and then back to the initial position.

## 3. Creating an iterator and traversing in both directions

`List` provides two ways to create a `ListIterator`:

```java
ListIterator<E> listIterator();
ListIterator<E> listIterator(int index);
```

Without passing an index, the cursor starts at position `0`, before the first element. Passing `index` starts the cursor immediately before the element at that index. Valid indices are in `[0, size()]`; passing a negative value or a value greater than `size()` throws `IndexOutOfBoundsException`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));

// Traverse forward from the beginning of the list.
ListIterator<String> forward = names.listIterator();
while (forward.hasNext()) {
    System.out.println(forward.next());
}

// The cursor is at the end after the loop above; it can be reused to traverse backward.
while (forward.hasPrevious()) {
    System.out.println(forward.previous());
}
```

The first loop prints `An`, `Binh`, `Chi`; the second loop prints `Chi`, `Binh`, `An`. There is no need to create a new iterator to go backward because after traversing forward through the entire list, the cursor is already at the end.

To traverse backward right from the start, create the iterator at `names.size()`:

```java
ListIterator<String> reverse = names.listIterator(names.size());
while (reverse.hasPrevious()) {
    System.out.println(reverse.previous());
}
```

To traverse backward from a position in the middle, pass that cursor position. For example, `names.listIterator(2)` places the cursor before `Chi`; the first call to `previous()` returns `Binh`, the element at index `1`.

## 4. Understanding indices accurately

`nextIndex()` and `previousIndex()` describe the two elements on either side of the cursor. They do not store the index of the element just read.

| Cursor position in `[A, B, C]` | `nextIndex()` | `previousIndex()` | Possible action |
| --- | ---: | ---: | --- |
| Before `A` | 0 | -1 | `next()` returns `A` |
| Between `A` and `B` | 1 | 0 | `next()` returns `B`, `previous()` returns `A` |
| Between `B` and `C` | 2 | 1 | `next()` returns `C`, `previous()` returns `B` |
| After `C` | 3 | 2 | `previous()` returns `C` |

Example:

```java
List<String> values = Arrays.asList("A", "B", "C");
ListIterator<String> iterator = values.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.next());          // B
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previous());      // B
System.out.println(iterator.nextIndex());     // 1
```

`list.get(index)` accesses a list element without changing the iterator's cursor. Conversely, `next()` and `previous()` retrieve an element according to the cursor position and then shift that position. Do not use an external index variable to assume or control the internal state of the iterator.

## 5. Inserting elements with `add()`

`add(element)` inserts the element at the cursor position. The new element is placed before the element that `next()` would return and after the element that `previous()` would return. After insertion, the cursor is positioned immediately after the new element; therefore, the next `next()` call returns the element that originally followed the insertion position.

```java
List<String> steps = new ArrayList<>(Arrays.asList("Draft", "Review", "Publish"));
ListIterator<String> iterator = steps.listIterator(1);

iterator.add("Peer review");

System.out.println(steps);            // [Draft, Peer review, Review, Publish]
System.out.println(iterator.next()); // Review
```

The cursor initially lies before `Review`. After inserting `Peer review`, it lies between `Peer review` and `Review`. `add()` does not return the inserted element and clears the state of the most recently returned element. Therefore, you cannot call `set()` or `remove()` based on the element prior to that `add()` call; you must call `next()` or `previous()` first.

## 6. Replacing elements with `set()`

`set(element)` replaces the element most recently returned by `next()` or `previous()`. This operation does not move the cursor and does not change the number of elements.

```java
List<String> names = new ArrayList<>(Arrays.asList("an", "binh"));
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String current = iterator.next();
    iterator.set(current.toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

`set()` is only valid after `next()` or `previous()` has returned an element and before `add()` or `remove()` invalidates that state. You may call `set()` multiple times consecutively for the same element as long as no `add()` or `remove()` occurs in between.

## 7. Removing elements with `remove()`

`remove()` removes the element most recently returned by `next()` or `previous()`. It can only be called once per traversal step that returns an element. After removing, you must call `next()` or `previous()` before removing again.

```java
List<String> steps = new ArrayList<>(Arrays.asList(
    "Draft", "Temporary note", "Review", "Publish"
));
ListIterator<String> iterator = steps.listIterator();

while (iterator.hasNext()) {
    String step = iterator.next();
    if (step.startsWith("Temporary")) {
        iterator.remove();
    }
}

System.out.println(steps); // [Draft, Review, Publish]
```

The direction of movement before removal determines how the cursor index changes:

- If the element was returned by `next()`, it sits to the left of the cursor. Removing that element shifts the cursor back by one numerical position.
- If the element was returned by `previous()`, it sits to the right of the cursor. Removing that element keeps the numerical position of the cursor unchanged; the next element shifts into the removed position.

Both cases keep the traversal continuing in the right order without skipping any unreturned element.

## 8. State contract of `add()`, `set()`, and `remove()`

Modification operations cannot be called arbitrarily. `set()` and `remove()` require a most recently returned element; `add()` inserts at the cursor and clears the last-returned element state.

| State before operation | `add()` | `set()` | `remove()` |
| --- | --- | --- | --- |
| Neither `next()` nor `previous()` called yet | Valid | `IllegalStateException` | `IllegalStateException` |
| Just called `next()` or `previous()` | Valid | Valid | Valid |
| Just called `set()` | Valid | Valid | Valid |
| Just called `add()` | Valid | `IllegalStateException` | `IllegalStateException` |
| Just called `remove()` | Valid | `IllegalStateException` | `IllegalStateException` |

If the list does not support updates, the corresponding operation may throw `UnsupportedOperationException`. `List.of(...)` creates an unmodifiable list. `Arrays.asList(...)` allows replacing elements with `set()` but does not allow adding or removing. If you need to change the size, use a modifiable list such as `ArrayList` or `LinkedList`.

## 9. Choosing `Iterator` or `ListIterator`

| Need | Suitable protocol | Reason |
| --- | --- | --- |
| Unidirectional traversal only on any `Collection` | `Iterator<E>` or `for-each` | Simpler API and works across many collection types |
| Removing the element just read | `Iterator<E>` or `ListIterator<E>` | Both support `remove()` on the most recently returned element |
| Backward traversal | `ListIterator<E>` | Has `hasPrevious()` and `previous()` |
| Starting at a specific position in the list | `ListIterator<E>` | Has `listIterator(index)` |
| Inserting at the current traversal position | `ListIterator<E>` | Has `add(element)` and updates the cursor |
| Replacing the element just read | `ListIterator<E>` | Has `set(element)` |
| Observing indices on both sides of the cursor | `ListIterator<E>` | Has `nextIndex()` and `previousIndex()` |

`ArrayList` and `LinkedList` both provide `ListIterator`, but their storage structures make operation costs differ. For `ArrayList`, stepping one element at a time is O(1); inserting or removing in the middle may require shifting elements. For `LinkedList`, stepping along links is O(1), but initializing an iterator at an arbitrary index requires finding the corresponding node. Sequential traversal with an iterator is generally more efficient than repeatedly calling `get(i)` on a `LinkedList`, since the latter can incur O(n²) total cost.

## 10. Modifying the list outside the iterator and concurrent traversal

For implementations like `ArrayList` and `LinkedList`, structurally modifying the list directly outside the iterator while an iteration is active can cause the iterator to fail-fast and throw `ConcurrentModificationException` on the next operation.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
names.add("Dung");                   // Structural modification outside the iterator

System.out.println(iterator.next()); // ArrayList may throw ConcurrentModificationException
```

If you need to insert or remove during traversal, use `ListIterator.add()` or `ListIterator.remove()`. `set()` replaces the current value without changing the list size. Fail-fast is a best-effort error detection mechanism, not a lock, and does not make a collection safe when accessed concurrently by multiple threads. If concurrent reads and writes exist, you need synchronization or a data structure with an appropriate concurrency policy.

## 11. Testing the `ListIterator` contract

Tests should verify the returned elements, cursor positions, and list contents after updates. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.ConcurrentModificationException;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ListIteratorContractTest {
    @Test
    void movesForwardAndBackwardAcrossTheSameElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(1);

        assertEquals(1, iterator.nextIndex());
        assertEquals(0, iterator.previousIndex());
        assertEquals("B", iterator.next());
        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void startsAtEndAndTraversesInReverse() {
        List<String> values = Arrays.asList("A", "B", "C");
        ListIterator<String> iterator = values.listIterator(values.size());

        assertFalse(iterator.hasNext());
        assertEquals(3, iterator.nextIndex());
        assertEquals(2, iterator.previousIndex());
        assertEquals("C", iterator.previous());
        assertEquals("B", iterator.previous());
        assertEquals("A", iterator.previous());
        assertFalse(iterator.hasPrevious());
    }

    @Test
    void addInsertsAtCursorAndMovesCursorAfterNewElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "C"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("B");

        assertEquals(Arrays.asList("A", "B", "C"), values);
        assertEquals(2, iterator.nextIndex());
        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));
        assertEquals("C", iterator.next());
    }

    @Test
    void setReplacesLastReturnedElementWithoutMovingCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("a", "b"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("a", iterator.next());
        int cursorBeforeSet = iterator.nextIndex();
        iterator.set("A");

        assertEquals(Arrays.asList("A", "b"), values);
        assertEquals(cursorBeforeSet, iterator.nextIndex());
    }

    @Test
    void removeAfterNextKeepsTheNextUnvisitedElementAvailable() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousKeepsCursorAtTheRemovedPosition() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("B", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "C"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals("C", iterator.next());
    }

    @Test
    void rejectsUpdateBeforeAnyElementWasReturned() {
        List<String> values = new ArrayList<>(Arrays.asList("A"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));
    }

    @Test
    void emptyListHasNoPreviousOrNextElement() {
        List<String> values = new ArrayList<>();
        ListIterator<String> iterator = values.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertEquals(0, iterator.nextIndex());
        assertEquals(-1, iterator.previousIndex());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void externalStructuralChangeCanTriggerFailFast() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();
        values.add("C");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void unmodifiableListRejectsIteratorMutation() {
        List<String> values = Collections.unmodifiableList(
            new ArrayList<>(Arrays.asList("A", "B"))
        );
        ListIterator<String> iterator = values.listIterator();

        assertThrows(UnsupportedOperationException.class, () -> iterator.add("C"));
    }
}
```

In addition to the tests above, verify that `listIterator(-1)` and `listIterator(size() + 1)` throw `IndexOutOfBoundsException`, test a single-element list, call `set()` multiple times after the same traversal step, and call `add()` followed immediately by `set()` or `remove()`. When testing fail-fast behavior, only verify the behavior of the specific implementation; do not rely on this exception for multi-threaded synchronization.

## 12. Common pitfalls

| Pitfall | Consequence | How to handle |
| --- | --- | --- |
| Treating `nextIndex()` as the index of the element just read | Selecting the wrong element to process | It is the index that the next `next()` call will return |
| Starting at `size() - 1` when intending to reverse-traverse the whole list | Skipping the last element | Create the iterator at `list.size()` and then call `previous()` |
| Thinking the cursor points at the current element | Confusing positions before and after operations | Model the cursor as the gap between two elements |
| Calling `remove()` or `set()` before `next()`/`previous()` | Receiving `IllegalStateException` | Only update an element that has been returned by the iterator |
| Calling `set()` or `remove()` immediately after `add()` | Receiving `IllegalStateException` | Move the iterator to receive a new element first |
| Modifying the list directly while the iterator is active | May receive `ConcurrentModificationException` | Use the iterator's update operations |
| Assuming every `List` allows adding and removing | May receive `UnsupportedOperationException` | Choose a modifiable implementation if updates are needed |

`ListIterator<E>` extends `Iterator<E>` for lists by adding bidirectional traversal, indices on both sides of the cursor, and modification operations at the traversal position. Picture the cursor as a gap between two elements: `next()` retrieves the element after the gap, and `previous()` retrieves the element before it. Once you master the contracts of `add()`, `set()`, and `remove()`, you can traverse and update lists in both directions without manually managing indices or adjusting the cursor yourself.
