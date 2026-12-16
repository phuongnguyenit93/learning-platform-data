# hasPrevious() and previous() in Reverse Traversal

In Java, `ListIterator<E>` extends the unidirectional traversal protocol of `Iterator<E>` with the ability to move backward. The two methods `hasPrevious()` and `previous()` allow a client to check for and retrieve the element before the iterator's current position. As a result, a list can be traversed from end to start or navigated back and forth around a position without creating a reversed copy.

To use these two methods properly, you must understand the position of a `ListIterator` as a boundary between two elements, rather than merely the index of a current element. `hasPrevious()` checks whether there is an element ahead of the boundary in the backward direction; `previous()` moves the boundary back one position and then returns the element it just crossed.

## 1. How does ListIterator differ from Iterator?

`Iterator<E>` provides basic traversal operations:

- `hasNext()` checks whether any elements remain ahead.
- `next()` returns the next element.
- `remove()` can remove the element just returned if the iterator supports it.

`ListIterator<E>` is intended for implementations of `List<E>` and adds bidirectional traversal capabilities:

| Method | Meaning |
|---|---|
| `hasNext()` | Is there an element immediately after the cursor? |
| `next()` | Returns the element immediately after the cursor and advances the cursor. |
| `hasPrevious()` | Is there an element immediately before the cursor? |
| `previous()` | Moves the cursor back and returns the element immediately before the cursor. |
| `nextIndex()` | The index that the next call to `next()` will return. |
| `previousIndex()` | The index that the next call to `previous()` will return. |
| `add(E)` | Inserts an element at the iterator's current position. |
| `set(E)` | Replaces the element just returned by `next()` or `previous()`. |
| `remove()` | Removes the element just returned by `next()` or `previous()`. |

An important difference: `Iterator` can traverse many kinds of collections, whereas `ListIterator` is tied to lists and index-based positions. You can obtain one via `listIterator()` or `listIterator(int index)` from a `List<E>` object.

## 2. The iterator position is a boundary between two elements

Suppose a list has the following elements:

~~~text
index:       0       1       2       3
          +-------+-------+-------+-------+
list:     |   A   |   B   |   C   |   D   |
          +-------+-------+-------+-------+
~~~

An iterator does not necessarily stand on an element. It stands between two elements, or at either end of the list. For a four-element list, there are five valid positions:

~~~text
          0       1       2       3       4
          |       |       |       |       |
          v       v       v       v       v
        | A |   | B |   | C |   | D |
~~~

In this model:

- `nextIndex()` returns the index of the element immediately after the boundary.
- `previousIndex()` returns the index of the element immediately before the boundary.
- `hasNext()` is true when `nextIndex()` is less than the list size.
- `hasPrevious()` is true when `previousIndex()` is non-negative.

For example, when the cursor is at position 2, it lies between B and C:

~~~text
          0       1       2       3       4
          |       |       |       |       |
list:   | A |   | B |   ^ C |   | D |
                        cursor
~~~

At this position:

- `nextIndex()` equals 2.
- `previousIndex()` equals 1.
- `next()` returns C and moves the cursor to position 3.
- `previous()` moves the cursor back to position 1 and returns B.

Understanding the cursor as a boundary accurately explains both forward and backward traversal and prevents confusion when the two methods are called alternately.

## 3. hasPrevious() checks for a preceding element

`hasPrevious()` returns `true` if the iterator can move back one position and return the element before the cursor. If the cursor is at the start of the list, the method returns `false`.

This method only inspects state; it does not move the cursor and does not consume an element. You can call it multiple times in a row without changing the result as long as the list is unmodified.

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.hasPrevious()); // false
System.out.println(iterator.hasNext());     // true
System.out.println(iterator.next());        // An
System.out.println(iterator.hasPrevious()); // true
~~~

An iterator created by `listIterator()` starts at position 0, before the first element. Since no element lies before that position, `hasPrevious()` returns `false`.

After calling `next()` once, the cursor lies between An and Bình. Then `hasPrevious()` returns `true` because An lies before the cursor.

## 4. previous() moves the cursor back and returns the preceding element

`previous()` performs two actions in exact order:

1. Moves the cursor one position toward the beginning of the list.
2. Returns the element immediately after the new cursor position—that is, the element just crossed.

If there is no preceding element, `previous()` throws `NoSuchElementException`. Therefore, you typically need to check `hasPrevious()` before calling it.

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi", "Dũng")
);

ListIterator<String> iterator = names.listIterator(names.size());

while (iterator.hasPrevious()) {
    String name = iterator.previous();
    System.out.println(name);
}
~~~

Output:

~~~text
Dũng
Chi
Bình
An
~~~

Here, `listIterator(names.size())` creates the iterator at the position after the last element. Hence, the first call to `previous()` returns the last element of the list. Each subsequent call steps back one more position until the beginning of the list.

There is no need to reverse the collection or copy elements into a new list. The iterator maintains its position and steps backward directly over the original list.

## 5. Starting reverse traversal from the end or an arbitrary position

`List` has two commonly used ways to create an iterator:

~~~java
ListIterator<E> listIterator()
ListIterator<E> listIterator(int index)
~~~

- `listIterator()` starts at position 0.
- `listIterator(index)` starts at the boundary before the element at index `index`. Valid index values range from 0 to `size()`, including the position immediately after the last element.

To traverse the entire list in reverse, pass `list.size()`:

~~~java
List<Integer> scores = new ArrayList<>(
    Arrays.asList(70, 85, 90, 100)
);

ListIterator<Integer> iterator = scores.listIterator(scores.size());

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// 100, 90, 85, 70
~~~

To traverse backward from a position in the middle of the list, pass the desired index:

~~~java
List<String> tasks = new ArrayList<>(
    Arrays.asList("Analysis", "Design", "Implementation", "Testing")
);

// Start before the element at index 3.
ListIterator<String> iterator = tasks.listIterator(3);

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Implementation, Design, Analysis
~~~

The iterator at position 3 lies between the element at index 2 and index 3. Thus, the first element returned when moving backward is the element at index 2, namely Implementation.

If you pass an index less than 0 or greater than `size()`, `listIterator(index)` throws `IndexOutOfBoundsException`.

## 6. Combining next() and previous()

Because the iterator sits at a boundary, you can reverse direction multiple times without losing elements. Calling `next()` and then `previous()` immediately afterward returns the same element:

~~~java
List<String> letters = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);

ListIterator<String> iterator = letters.listIterator(1);

System.out.println(iterator.next());     // B
System.out.println(iterator.previous()); // B
System.out.println(iterator.next());     // B
~~~

State explanation:

| Operation | Cursor before | Return value | Cursor after |
|---|---:|---|---:|
| Create iterator at index 1 | 1 | — | 1 |
| `next()` | 1 | B | 2 |
| `previous()` | 2 | B | 1 |
| `next()` | 1 | B | 2 |

Similarly, calling `previous()` and then `next()` immediately afterward also returns the same element, provided the list has not been modified between the two calls.

This is useful when an algorithm needs to look back one element to check a condition and then return to the original traversal direction. However, track the cursor clearly after each operation to avoid accidentally processing the same element twice.

## 7. Reverse traversal with ListIterator and element processing

A practical example is traversing an action history list from newest to oldest:

~~~java
List<String> history = new ArrayList<>(
    Arrays.asList(
        "Create account",
        "Log in",
        "Update profile",
        "Change password"
    )
);

ListIterator<String> iterator = history.listIterator(history.size());

while (iterator.hasPrevious()) {
    String action = iterator.previous();
    System.out.println(action);
}
~~~

Output:

~~~text
Change password
Update profile
Log in
Create account
~~~

If you want to find the most recent action matching a condition, you can stop as soon as it is found:

~~~java
String latestLogin = null;
ListIterator<String> iterator = history.listIterator(history.size());

while (iterator.hasPrevious()) {
    String action = iterator.previous();

    if (action.equals("Log in")) {
        latestLogin = action;
        break;
    }
}
~~~

Reverse traversal is well suited when the newest elements sit at the end of a list, such as history, event logs, or chronological task lists. For large lists, starting with `listIterator(size)` avoids creating a reversed copy just to search from the end.

## 8. Interaction with remove(), set(), and add()

`ListIterator` allows modifying the list at the traversal position. These operations have their own state rules:

- `remove()` removes the element most recently returned by `next()` or `previous()`. Each successful traversal step permits only one removal.
- `set(E)` replaces the element most recently returned by `next()` or `previous()`. It cannot be called before a successful traversal step, or after the most recent `add()` or `remove()` operation.
- `add(E)` inserts the element directly at the cursor: before the element `next()` will return and after the element `previous()` will return. After adding, the cursor lies after the new element.

Example replacing an element just retrieved while moving backward:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> iterator = names.listIterator(names.size());

String last = iterator.previous(); // Chi
iterator.set("Châu");

System.out.println(names); // [An, Bình, Châu]
~~~

Example inserting at the cursor position during reverse traversal:

~~~java
List<String> steps = new ArrayList<>(
    Arrays.asList("Analysis", "Implementation")
);

ListIterator<String> iterator = steps.listIterator(steps.size());

iterator.previous(); // Implementation, cursor sits before Implementation
iterator.add("Testing");

System.out.println(steps); // [Analysis, Testing, Implementation]
~~~

After calling `add()`, you cannot call `remove()` or `set()` to affect the element traversed beforehand. Call `next()` or `previous()` successfully to re-establish a target element before using `set()` or `remove()`.

### How does the cursor change when removing?

When `remove()` removes the element just returned:

- If the most recent step was `next()`, the cursor moves back one position because the element at that position is removed.
- If the most recent step was `previous()`, the cursor keeps its position because the removed element lay immediately ahead of the cursor (to its right).

This rule ensures the next element is not skipped even though the list shifts after removal.

## 9. Performance and list modification notes

`ListIterator` is an interface; the cost of operations depends on the list type:

| Operation | ArrayList | LinkedList |
|---|---|---|
| `next()` / `previous()` once the iterator is positioned | O(1) | O(1) |
| Creating an iterator at the start | O(1) | O(1) |
| Creating an iterator at an arbitrary index | O(1) to initialize index state | O(n) in the general case to locate the position |
| Removing an element at the cursor | May shift trailing elements, O(n) | Re-links node pointers, O(1) once positioned |
| Traversing the entire list in one direction | O(n) | O(n) |

With `ArrayList`, the iterator uses an index and accesses elements directly. With `LinkedList`, the iterator holds references to nodes to step along links. Creating an iterator at an index in the middle of a linked list requires walking nodes to find that position.

Iterators of standard lists like `ArrayList` and `LinkedList` typically apply a fail-fast mechanism. If the list is structurally modified directly outside the iterator during traversal, the next operation may throw `ConcurrentModificationException`. Use `ListIterator.remove()` or `add()` when changes are needed during traversal according to the contract.

Fail-fast is a best-effort error detection mechanism, not a synchronization mechanism. It does not make a list safe when multiple threads modify data concurrently. If concurrent access is needed, use a collection with an appropriate concurrency contract, a snapshot, or synchronize all operations under a consistent policy.

## 10. Testing hasPrevious() and previous()

Tests should cover the start position, end position, empty list, and direction changes. Example with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class BidirectionalIteratorTest {
    @Test
    void startsAtBeginningAndHasNoPrevious() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        assertFalse(iterator.hasPrevious());
        assertTrue(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void traversesFromEndToBeginning() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(10, 20, 30)
        );
        ListIterator<Integer> iterator = values.listIterator(values.size());

        assertTrue(iterator.hasPrevious());
        assertEquals(30, iterator.previous());
        assertEquals(20, iterator.previous());
        assertEquals(10, iterator.previous());

        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void nextThenPreviousReturnsTheSameElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(1);

        assertEquals("B", iterator.next());
        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void previousThenNextReturnsTheSameElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void emptyListHasNoNextOrPrevious() {
        List<String> values = new ArrayList<>();
        ListIterator<String> iterator = values.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void removeAfterPreviousKeepsCursorAtCorrectBoundary() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(3);

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }
}
~~~

These tests confirm:

- A new iterator starts at the beginning of the list, so there is no preceding element yet.
- An iterator starting at the end can traverse the entire list in reverse.
- Calling `next()` then `previous()` returns the same element if there is no intervening change.
- Calling `previous()` then `next()` also returns the same element.
- An empty list has no elements in either direction.
- Removing the element just received while moving backward keeps the cursor at the correct boundary.

When expanding tests, add cases starting from a middle position, calling `hasPrevious()` repeatedly, combining `add()` and `set()`, and structurally modifying the list outside the iterator.

## 11. Checklist when using reverse traversal

Before using `ListIterator` in the backward direction, check:

1. The iterator is created at an appropriate position; use `listIterator(list.size())` to start from the end.
2. `hasPrevious()` only checks backward availability and does not change the cursor.
3. `previous()` is called when a preceding element exists; otherwise it throws `NoSuchElementException`.
4. The cursor is understood as the boundary between the preceding element and the following element.
5. When changing direction, verify which element will be returned to avoid unintended duplicate processing.
6. If using `remove()`, `set()`, or `add()`, follow the calling preconditions of each method.
7. Do not structurally modify the list directly outside the iterator during traversal if the implementation uses fail-fast.

`hasPrevious()` and `previous()` turn `ListIterator` into a true bidirectional traversal tool. By starting from the right position and understanding the cursor as a boundary, a client can move backward, switch directions, and edit the list without manually managing indices or copying data.
