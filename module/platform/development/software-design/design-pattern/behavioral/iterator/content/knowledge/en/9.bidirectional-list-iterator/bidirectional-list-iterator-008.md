# remove(): Removing the Element Just Returned by next() or previous()

ListIterator<E> allows traversing a list in both directions and modifying the list at the current traversal position. An important operation is remove(): it removes the element most recently returned by next() or previous(). The removed element is determined by the iterator's movement history, not simply by which element happens to sit next to the cursor.

This rule is useful when filtering a list, eliminating processed items, or removing elements while traversing backward. Calling list.remove(index) directly while an iterator is active can change the list structure outside the iterator and invalidate traversal. Using iterator.remove() lets the iterator update its own cursor state according to the contract.

## The cursor lies between two elements

ListIterator maintains a position called the cursor, located between two adjacent elements. The element that next() will return lies to the right of the cursor; the element that previous() will return lies to the left of the cursor.

For the list [A, B, C, D], the cursor at position 2 means:

~~~text
[A, B | C, D]
       ^
     cursor
~~~

At this position:

- next() returns C and shifts the cursor right, to position 3.
- previous() returns B and shifts the cursor left, to position 1.
- nextIndex() returns the index that next() will return; at position 2, the result is 2.
- previousIndex() returns the index that previous() will return; at position 2, the result is 1.

The cursor is not an element. It is the boundary between the traversed portion and the untraversed portion. This model explains why, after removing the element just returned, the cursor needs to stay at the proper logical position in the updated list.

## Contract of remove()

According to the ListIterator contract, remove() removes the element most recently returned by next() or previous(). Only one remove() call is permitted per successful movement call. If neither next() nor previous() has been called yet, or the element just returned has already been removed, or add() was called after that movement, remove() must throw IllegalStateException.

You can remember the rules as follows:

- A successful next() or previous() identifies the element eligible for removal.
- remove() removes that exact element from the list.
- After remove(), the last-returned element state is cleared; you must move again with next() or previous() before calling remove() again.
- add() also forfeits the right to remove() the element returned prior to it.
- If the implementation does not support removal, remove() may throw UnsupportedOperationException.

remove() takes neither an index nor a value as a parameter. The iterator already knows the node/element to remove from the state of the most recent movement.

## Removing after next(): the cursor stays before the next element

Suppose the list is [A, B, C, D] and the cursor is at position 2, immediately before C:

1. next() returns C. The cursor shifts to position 3, immediately before D.
2. remove() removes C from the list.
3. The list becomes [A, B, D]. The cursor sits at position 2, immediately before D.

Before removal, nextIndex() is 3. After removing the element to the left of the cursor, the cursor index decreases to 2. The subsequent next() returns D; the iterator neither skips D nor returns C again.

| Moment | List | Operation / result | nextIndex() |
|---|---|---|---:|
| Initially | [A, B, C, D] | Cursor before C | 2 |
| After next() | [A, B, C, D] | Returns C; cursor before D | 3 |
| After remove() | [A, B, D] | Removes C; cursor still before D | 2 |
| After next next() | [A, B, D] | Returns D | 3 |

Example with ArrayList:

~~~java
List<String> names =
    new ArrayList<>(Arrays.asList("A", "B", "C", "D"));

ListIterator<String> iterator = names.listIterator(2);

String current = iterator.next(); // "C"
iterator.remove();

System.out.println(names);            // [A, B, D]
System.out.println(iterator.next());  // "D"
~~~

The key point is that remove() deletes C, the element just returned by next(), rather than deleting D, the upcoming element.

## Removing after previous(): the cursor stays before the element just returned

Still using the list [A, B, C, D], with the cursor starting at position 2, immediately before C:

1. previous() returns B. The cursor shifts left to position 1, immediately before B.
2. remove() removes B.
3. The list becomes [A, C, D]. The cursor remains at position 1, immediately before C.

In this case, nextIndex() is 1 both before and after remove(). The removed element lay to the right of the cursor after previous() returned it, so removing it does not change the cursor's index.

| Moment | List | Operation / result | nextIndex() |
|---|---|---|---:|
| Initially | [A, B, C, D] | Cursor before C | 2 |
| After previous() | [A, B, C, D] | Returns B; cursor before B | 1 |
| After remove() | [A, C, D] | Removes B; cursor still before C | 1 |
| After next() | [A, C, D] | Returns C | 2 |

Example:

~~~java
List<String> names =
    new ArrayList<>(Arrays.asList("A", "B", "C", "D"));

ListIterator<String> iterator = names.listIterator(2);

String current = iterator.previous(); // "B"
iterator.remove();

System.out.println(names);            // [A, C, D]
System.out.println(iterator.next());  // "C"
~~~

Both cases share the same contract: remove the most recently returned element. The difference lies in the direction of movement that brought the cursor to its current position. When implementing a custom ListIterator, you must adjust the index or pointer reference according to that direction.

## Removing multiple elements during forward traversal

An application often needs to eliminate all items matching a condition. For example, removing completed tasks:

~~~java
List<String> tasks = new ArrayList<>(Arrays.asList(
    "pending: prepare report",
    "done: send invoice",
    "done: archive request",
    "pending: review design"
));

ListIterator<String> iterator = tasks.listIterator();

while (iterator.hasNext()) {
    String task = iterator.next();
    if (task.startsWith("done:")) {
        iterator.remove();
    }
}

System.out.println(tasks);
// [pending: prepare report, pending: review design]
~~~

The loop calls next() to retrieve the current element. If the element needs to be removed, iterator.remove() removes that exact element and keeps the cursor in the right position for the loop to continue. There is no need to manually decrement an index or call tasks.remove(task).

If you call tasks.remove(task) directly inside the loop, ArrayList's iterator typically detects the external structural modification and throws ConcurrentModificationException on the next operation. Using iterator.remove() is the approach designed for this operation.

## Removing multiple elements during backward traversal

ListIterator can also start from the end of the list and move toward the start using previous(). This approach is useful when you want to process items in reverse order or remove elements from the end first:

~~~java
List<String> files = new ArrayList<>(Arrays.asList(
    "report.tmp",
    "summary.txt",
    "cache.tmp",
    "readme.md"
));

ListIterator<String> iterator = files.listIterator(files.size());

while (iterator.hasPrevious()) {
    String file = iterator.previous();
    if (file.endsWith(".tmp")) {
        iterator.remove();
    }
}

System.out.println(files);
// [summary.txt, readme.md]
~~~

Each previous() call returns an element to the left of the cursor. remove() removes the returned element and the cursor remains at the slot before the next element in the backward traversal direction. Therefore, the next previous() call continues with the element preceding the removed one.

## Operations that forfeit the right to remove()

remove() cannot be called arbitrarily. ListIterator tracks the most recently returned element and the state of operations performed since that movement.

| Operation sequence | Result of remove() |
|---|---|
| Create iterator; call remove() | IllegalStateException |
| next(); remove() | Removes element returned by next() |
| previous(); remove() | Removes element returned by previous() |
| next(); remove(); remove() | Second remove() throws IllegalStateException |
| next(); add(x); remove() | IllegalStateException because add() cleared last-returned state |
| next(); set(x); remove() | Removes last-returned element, now holding value x |

set() replaces the value of the element just returned without changing the list's structure. Therefore, it does not forfeit the ability to remove() that element. Conversely, add() inserts an element at the cursor and clears lastReturned state; calling remove() right after add() is invalid.

Example:

~~~java
List<String> values =
    new ArrayList<>(Arrays.asList("old", "keep"));
ListIterator<String> iterator = values.listIterator();

iterator.next();       // "old"
iterator.set("new");   // Replaces value of element just returned
iterator.remove();    // Removes element "new"

System.out.println(values); // [keep]
~~~

After remove() succeeds, you must successfully call next() or previous() before calling remove() again. Calling hasNext(), hasPrevious(), nextIndex(), or previousIndex() does not grant a new removal right because they do not return an element.

## Distinguishing IllegalStateException and ConcurrentModificationException

These two exceptions signify two different problems:

- **IllegalStateException** occurs when calling remove() without a valid element returned by next()/previous(), or when that state was already invalidated by a prior remove()/add().
- **ConcurrentModificationException** may occur when the list is structurally modified directly outside the iterator while the iterator is active, on fail-fast implementations like ArrayList.
- **UnsupportedOperationException** may occur if the list or iterator does not support removal.

Fail-fast is only a best-effort error detection mechanism; it is not a thread-synchronization guarantee across multiple threads. If multiple threads modify the list concurrently, you need synchronization or a data structure with an appropriate concurrency policy.

## Testing the remove() contract with JUnit 5

Tests should cover both movement directions, invalid states, and the effects of add()/set():

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorRemoveTest {
    @Test
    void removeDeletesElementJustReturnedByNext() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("C", iterator.next());
        assertEquals(3, iterator.nextIndex());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B", "D"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals("D", iterator.next());
    }

    @Test
    void removeDeletesElementJustReturnedByPrevious() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
        iterator.remove();

        assertEquals(Arrays.asList("A", "C", "D"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals("C", iterator.next());
    }

    @Test
    void removeBeforeMovingThrowsIllegalStateException() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("A", "B"), values);
    }

    @Test
    void cannotRemoveTwiceAfterOneMovement() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("B"), values);
    }

    @Test
    void addForfeitsRightToRemovePreviousElement() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.add("X");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("A", "X", "B"), values);
    }

    @Test
    void setStillAllowsRemovingElementJustReturned() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.set("A*");
        iterator.remove();

        assertEquals(Arrays.asList("B"), values);
    }
}
~~~

The first two tests are central: one tests removal after next(), and the other tests removal after previous(). They verify that the iterator deletes the exact element just returned and maintains nextIndex() at the proper logical position. The other tests verify that remove() is only valid when there is a most recent successful movement, add() cancels prior removal rights, and set() still targets the element just returned.

## Guidelines for applying remove()

- Use ListIterator.remove() to remove the element just returned by next() or previous().
- Understand the cursor as a slot between two elements; after removal, the iterator keeps the slot at the corresponding logical position in the updated list.
- After next() then remove(), nextIndex() decreases by one; after previous() then remove(), nextIndex() stays unchanged.
- Do not call remove() before moving or repeatedly without a new next()/previous().
- add() clears the last-returned element state; set() replaces that element's value while preserving the ability to remove().
- Do not modify the list structure directly via list.remove() while the iterator is active.

When following this contract properly, ListIterator can safely remove the element just returned in either direction. The caller focuses on business conditions, while the iterator handles updating the cursor and traversal state after the list changes.
