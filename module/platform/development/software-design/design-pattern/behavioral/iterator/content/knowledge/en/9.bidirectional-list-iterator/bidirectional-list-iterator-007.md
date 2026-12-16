# Switching Between next() and previous() Without Confusing the Returned Element

`ListIterator<E>` allows traversing a `List<E>` in both directions. The most common source of confusion is that the iterator does not stand on an element; it stands **between two elements**. `next()` retrieves the element to the right of the cursor and shifts the cursor right, while `previous()` retrieves the element to the left of the cursor and shifts the cursor left. Therefore, if you call `next()` and then immediately call `previous()`, the two calls return the same element.

Understanding the cursor position and the two indices `nextIndex()`/`previousIndex()` helps you switch directions without skipping elements or reading duplicates unintentionally. The same model also explains how `add()`, `set()`, and `remove()` affect the list and the iterator's state.

## 1. The cursor lies between two elements

Suppose a list has four elements:

```text
Element index:     0       1       2       3
List:             "A"     "B"     "C"     "D"
```

When creating a `ListIterator` at index `2`, the cursor sits immediately before the element at index `2`, meaning between `"B"` and `"C"`:

```text
"A"       "B"       |       "C"       "D"
                      ^
                    cursor
```

At this position:

- `nextIndex()` returns `2`, the index of the element `next()` will return.
- `previousIndex()` returns `1`, the index of the element `previous()` will return.
- `next()` returns `"C"`, then the cursor moves between `"C"` and `"D"`.
- `previous()` returns `"B"`, then the cursor moves between `"A"` and `"B"`.

`ListIterator` does not need to store a single "current element" index. It manages a position between two elements, and which element is returned depends on the next direction of movement.

## 2. Switching between next() and previous()

The following example creates a cursor before `"C"`:

```java
List<String> letters = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
ListIterator<String> iterator = letters.listIterator(2);

System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1

System.out.println(iterator.next());     // C
System.out.println(iterator.previous()); // C
System.out.println(iterator.previous()); // B
System.out.println(iterator.next());     // B
```

Tracing the cursor after each call:

| Operation | Returned element | Cursor position after operation | `nextIndex()` | `previousIndex()` |
| --- | --- | --- | ---: | ---: |
| Start at `listIterator(2)` | — | Before `C` | 2 | 1 |
| `next()` | `C` | After `C`, before `D` | 3 | 2 |
| `previous()` | `C` | Before `C` | 2 | 1 |
| `previous()` | `B` | Before `B` | 1 | 0 |
| `next()` | `B` | After `B`, before `C` | 2 | 1 |

Rules to remember:

- `next()` returns the element at `nextIndex()` and increments the cursor position by one.
- `previous()` returns the element at `previousIndex()` and decrements the cursor position by one.
- `next()` followed by `previous()` returns the same element again if no other operation changed state in between.
- `previous()` followed by `next()` also returns the same element again if no other operation occurred in between.

Having two consecutive calls return the same element is not a duplicate-data bug. The cursor crossed that element in one direction and then crossed back over it in the reverse direction.

## 3. Meaning of nextIndex() and previousIndex()

The two index methods tell you which element will be returned if you move in a given direction. They do not return the index of a "currently selected" element.

For a list with `size` elements, the boundary values are:

| Cursor position | `nextIndex()` | `previousIndex()` | `hasNext()` | `hasPrevious()` |
| --- | ---: | ---: | --- | --- |
| Start of list | 0 | -1 | `true` if list is non-empty | `false` |
| Before element at index `i` | `i` | `i - 1` | `i < size` | `i > 0` |
| End of list | `size` | `size - 1` | `false` | `true` if list is non-empty |

`nextIndex()` can equal `size`, and `previousIndex()` can equal `-1`. These are valid index values describing cursor positions at the end or start; they are not indices that can be used to access the list directly.

## 4. Traversing the entire list in reverse

To traverse from end to start, create the iterator at position `list.size()`:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");
ListIterator<String> iterator = names.listIterator(names.size());

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Chi
// Binh
// An
```

When created at `size()`, the cursor lies after the last element. The first `previous()` returns the last element, and then the cursor shifts steadily toward the start.

If you create the iterator with `listIterator()` without passing an index, the cursor starts at the beginning of the list. Then `hasPrevious()` returns `false` and calling `previous()` throws `NoSuchElementException`.

## 5. Boundaries and starting positions

`List.listIterator()` creates an iterator at the start of the list. `List.listIterator(int index)` creates an iterator immediately before the element at index `index`. The index must be in the range `0` to `size`, inclusive of `size`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));

ListIterator<String> atStart = names.listIterator(0);
ListIterator<String> beforeBinh = names.listIterator(1);
ListIterator<String> atEnd = names.listIterator(names.size());
```

For an empty list, the only valid index is `0`. At this position, both `hasNext()` and `hasPrevious()` return `false`.

| Scenario | Behavior |
| --- | --- |
| Calling `previous()` at start of list | Throws `NoSuchElementException` |
| Calling `next()` at end of list | Throws `NoSuchElementException` |
| Creating `listIterator(-1)` | Throws `IndexOutOfBoundsException` |
| Creating `listIterator(size() + 1)` | Throws `IndexOutOfBoundsException` |
| Calling `nextIndex()` at end | Returns `size()` |
| Calling `previousIndex()` at start | Returns `-1` |

Check `hasNext()` before calling `next()` and `hasPrevious()` before calling `previous()` unless exceptions are handled otherwise.

## 6. State model of ListIterator

`ListIterator<E>` extends `Iterator<E>`, adding backward traversal, index inspection, and list updates. Main operations:

| Method | Meaning |
| --- | --- |
| `hasNext()` | Any element to the right of the cursor? |
| `next()` | Returns element to the right of the cursor and shifts cursor right |
| `hasPrevious()` | Any element to the left of the cursor? |
| `previous()` | Returns element to the left of the cursor and shifts cursor left |
| `nextIndex()` | Index of the element `next()` will return |
| `previousIndex()` | Index of the element `previous()` will return |
| `add(E e)` | Inserts element at the cursor |
| `set(E e)` | Replaces element most recently returned by `next()` or `previous()` |
| `remove()` | Removes element most recently returned by `next()` or `previous()` |

`add`, `set`, and `remove` are optional operations. An unmodifiable list may throw `UnsupportedOperationException` when these methods are called.

## 7. Inserting elements with add()

`add(element)` inserts the element at the cursor position. After insertion, the cursor lies after the new element. Thus:

- The next `previous()` returns the element just inserted.
- The next `next()` returns the element that lay to the right of the cursor before insertion.
- `add()` does not invalidate the current iterator; the iterator adjusts its own state.

Example:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator(1); // Before Binh

iterator.add("Chi");
System.out.println(names);             // [An, Chi, Binh]
System.out.println(iterator.previous()); // Chi
System.out.println(iterator.next());     // Chi
System.out.println(iterator.next());     // Binh
```

After `add("Chi")`, the cursor sits between `"Chi"` and `"Binh"`. `previous()` moves left and returns `"Chi"`; `next()` moves right and also returns `"Chi"`. Only another `next()` returns `"Binh"`.

## 8. Replacing elements with set()

`set(element)` replaces the element most recently returned by `next()` or `previous()`. It does not arbitrarily replace an element at the cursor position.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

String first = iterator.next(); // An
iterator.set("Anh");
System.out.println(names); // [Anh, Binh, Chi]

String last = iterator.previous(); // Anh
iterator.set("An Nguyen");
System.out.println(names); // [An Nguyen, Binh, Chi]
```

After `next()` returns `"An"`, the cursor lies after that element; `set()` replaces the element just returned. Then `previous()` moves back and returns the corresponding element, and `set()` again replaces the element just received.

`set()` is only valid when a `next()` or `previous()` call has returned an element and neither `add()` nor `remove()` has been called since that movement. If no element has been returned yet, or an `add()`/`remove()` operation cleared the returned-element state, `set()` throws `IllegalStateException`.

## 9. Removing elements with remove()

`remove()` removes the element most recently returned by `next()` or `previous()`, regardless of which direction was just used. After removal, you cannot call `remove()` again or call `set()` until the iterator returns a new element via `next()` or `previous()`.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
System.out.println(iterator.next()); // Binh
System.out.println(iterator.previous()); // Binh
iterator.remove();

System.out.println(names); // [An, Chi]
System.out.println(iterator.next()); // Chi
```

The `previous()` call returned `"Binh"`, so `remove()` removes `"Binh"`. After removal, the cursor remains positioned between `"An"` and `"Chi"`; therefore the next `next()` returns `"Chi"`.

Valid states for update operations:

| Operation sequence | Result |
| --- | --- |
| `remove()` before `next()`/`previous()` | `IllegalStateException` |
| `next()` then `remove()` | Valid if implementation supports removal |
| `previous()` then `remove()` | Valid if implementation supports removal |
| `next()` then `remove()` then `remove()` | Second `remove()` throws `IllegalStateException` |
| `next()` then `add()` then `set()` | `IllegalStateException` because `add()` clears returned-element state |
| `next()` then `set()` | Valid if implementation supports replacement |

## 10. Combining direction changes with updates

When traversing in both directions, read the returned element before updating. This ensures you know exactly which element `set()` or `remove()` will affect.

Example normalizing names starting with lowercase `a` during forward traversal, then traversing backward to display them:

```java
List<String> names = new ArrayList<>(Arrays.asList("an", "Binh", "anh", "Chi"));
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("a")) {
        iterator.set(name.toUpperCase(Locale.ROOT));
    }
}

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Chi
// ANH
// Binh
// AN
```

After the forward loop, the cursor is at the end of the list. The second loop uses `previous()`, so it traverses from end to start. `set()` updates contents in place without changing the element count or invalidating the cursor.

## 11. Comparing ListIterator on ArrayList and LinkedList

`ListIterator` is a common abstraction of `List`, but movement and update costs depend on the storage structure:

| Operation | `ArrayList` | `LinkedList` |
| --- | --- | --- |
| Create iterator at start | `O(1)` | `O(1)` |
| Create iterator at index `i` | `O(1)` | `O(min(i, n - i))` to locate node |
| `next()` / `previous()` once cursor is positioned | `O(1)` | `O(1)` |
| `set()` | `O(1)` | `O(1)` |
| `add()` or `remove()` at cursor position | Potentially `O(n)` due to array shifting | `O(1)` once node is positioned |

If frequent indexed access is needed, `ArrayList` is usually more suitable. If heavy insertion/removal occurs at active traversal positions where a cursor is already held, `LinkedList` can avoid array shifting. However, creating an initial iterator at a middle index of a `LinkedList` still requires walking nodes.

Do not assume `ListIterator` makes every operation have the same cost across all list types. The abstraction keeps usage consistent; the implementation determines the structure and cost.

## 12. Testing direction switching

JUnit 5 can verify that `next()` followed by `previous()` returns the same element, cursor indices, and behavior at both ends of the list:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BidirectionalListIteratorTest {
    @Test
    void switchingDirectionReturnsTheSameElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("C", iterator.next());
        assertEquals("C", iterator.previous());
        assertEquals("B", iterator.previous());
        assertEquals("B", iterator.next());
    }

    @Test
    void boundariesAreReportedCorrectly() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> atStart = values.listIterator();

        assertFalse(atStart.hasPrevious());
        assertEquals(-1, atStart.previousIndex());
        assertThrows(NoSuchElementException.class, atStart::previous);

        ListIterator<String> atEnd = values.listIterator(values.size());
        assertFalse(atEnd.hasNext());
        assertEquals(values.size(), atEnd.nextIndex());
        assertThrows(NoSuchElementException.class, atEnd::next);
    }

    @Test
    void reverseTraversalVisitsEveryElementInReverseOrder() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(values.size());
        List<String> visited = new ArrayList<>();

        while (iterator.hasPrevious()) {
            visited.add(iterator.previous());
        }

        assertEquals(Arrays.asList("C", "B", "A"), visited);
    }

    @Test
    void addInsertsAtCursorAndLeavesCursorAfterInsertedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(Arrays.asList("A", "X", "B"), values);
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousRemovesTheReturnedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }
}
```

The tests above verify not only returned elements but also the cursor position after each movement direction. This is an effective way to catch bugs like "moving backward then forward skips an element" or "switching direction unexpectedly returns an adjacent element".

## 13. Common mistakes when switching directions

- Thinking `previous()` returns the element just returned by `next()` without checking whether any other operation moved the cursor.
- Treating the cursor as the index of a current element rather than a position between two elements.
- Confusing `nextIndex()` with the index of the element just returned. It is the index `next()` will return next.
- Calling `previous()` at the start or `next()` at the end without boundary checks.
- Creating the iterator at `size() - 1` when intending to start reverse traversal; the right position to start after the last element is `size()`.
- Assuming `set()` replaces the element at the cursor, when it replaces the most recently returned element.
- Calling `remove()` twice consecutively or calling `set()` after `add()`/`remove()` without a new `next()`/`previous()`.
- Assuming every `List` implementation supports updates via `ListIterator`.

## Conclusion

`ListIterator` sits between two elements. `next()` takes the element to the right of the cursor and moves right; `previous()` takes the element to the left of the cursor and moves left. Therefore, reversing direction right after a movement returns the same element again. `nextIndex()` and `previousIndex()` describe the two elements that can be received next, while `add()`, `set()`, and `remove()` follow the state of the most recently returned element. Tracking the cursor step by step and testing both boundaries enables accurate bidirectional traversal without confusing elements.
