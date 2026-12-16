# `IndexOutOfBoundsException` and `NoSuchElementException` by `ListIterator` Operation

In the chapter **Bidirectional Traversal and Modification with `ListIterator<E>`** of the `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR` module, we need to determine precisely which operations throw `IndexOutOfBoundsException` and which throw `NoSuchElementException`. These two exceptions often appear when working with indices and traversal boundaries, but they represent two distinct errors: the starting index is outside the valid range, or the iterator is asked to move when no element remains in that direction.

`ListIterator<E>` extends `Iterator<E>` for lists. It can traverse forward, traverse backward, and support several update operations at the cursor position. To handle exceptions properly, first understand that the `ListIterator` cursor lies between elements and identify the indices it reports.

## 1. The `ListIterator` cursor lies between elements

For a list with three elements `A`, `B`, `C`, there are four valid cursor positions:

```text
Position 0     Position 1     Position 2     Position 3
   ^              ^              ^              ^
   |              |              |              |
   A       B      C
```

Each position is a slot between elements, including before the first element and after the last element. If the cursor is currently at position `i`:

- `nextIndex()` returns `i`, which is the index of the element `next()` will return if an element remains.
- `previousIndex()` returns `i - 1`, which is the index of the element `previous()` will return if an element remains.
- `next()` retrieves the element to the right of the cursor and shifts the cursor to the right.
- `previous()` retrieves the element to the left of the cursor and shifts the cursor to the left.

For a list of size `n`, valid cursor positions run from `0` to `n`, inclusive. At position `0`, there is no preceding element; at position `n`, there is no following element.

## 2. `IndexOutOfBoundsException` when creating a `ListIterator` at an invalid index

The `List.listIterator(int index)` method creates an iterator starting at `index`. This index is a cursor position, not the index of an element to retrieve. Therefore, the valid range is:

\[
0 \leq index \leq list.size()
\]

For example, for a three-element list, the valid starting indices are `0`, `1`, `2`, `3`. Index `3` is valid because it places the cursor after the last element; the iterator there has no next element, yet can still traverse backward.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

ListIterator<String> atStart = names.listIterator(0); // Valid
ListIterator<String> atMiddle = names.listIterator(1); // Valid
ListIterator<String> atEnd = names.listIterator(3); // Valid

names.listIterator(-1); // IndexOutOfBoundsException
names.listIterator(4);  // IndexOutOfBoundsException
```

General rule: `index < 0` or `index > list.size()` causes `listIterator(index)` to throw `IndexOutOfBoundsException`. A value equal to `size()` is accepted.

A common point of confusion is that `listIterator(3)` on a three-element list is completely valid, whereas `list.get(3)` is invalid. `get(index)` requires the index of an existing element, so its range is `0` through `size() - 1`. `listIterator(index)` requires a cursor position, so it also includes position `size()` at the end of the list.

## 3. `NoSuchElementException` when moving past a boundary

After creating a valid iterator, movement operations report `NoSuchElementException` if there is no element in the requested direction:

- `next()` throws `NoSuchElementException` when `hasNext()` is `false`.
- `previous()` throws `NoSuchElementException` when `hasPrevious()` is `false`.

Example:

```java
List<String> names = List.of("An", "Bình", "Chi");

ListIterator<String> atStart = names.listIterator();
atStart.previous(); // NoSuchElementException: no preceding element

ListIterator<String> atEnd = names.listIterator(names.size());
atEnd.next(); // NoSuchElementException: no following element
```

The two calls above differ from creating an iterator at an invalid index. The iterator was created successfully; the error occurs when requesting an element that does not exist in the movement direction.

## 4. Exception table by operation

| Operation | Condition | Result or exception |
|---|---|---|
| `list.listIterator(index)` | `0 <= index <= size` | Creates iterator at position `index`. |
| `list.listIterator(index)` | `index < 0` or `index > size` | `IndexOutOfBoundsException`. |
| `hasNext()` | Element exists to the right of cursor | Returns `true`. |
| `hasNext()` | No element to the right of cursor | Returns `false`. |
| `next()` | Element exists to the right of cursor | Returns element and advances cursor. |
| `next()` | No element to the right of cursor | `NoSuchElementException`. |
| `hasPrevious()` | Element exists to the left of cursor | Returns `true`. |
| `hasPrevious()` | No element to the left of cursor | Returns `false`. |
| `previous()` | Element exists to the left of cursor | Returns element and moves cursor back. |
| `previous()` | No element to the left of cursor | `NoSuchElementException`. |
| `nextIndex()` | At any valid position | Returns next element index; may equal `size`. |
| `previousIndex()` | At any valid position | Returns previous element index; may equal `-1`. |

`hasNext()` and `hasPrevious()` are checks performed before moving. They do not retrieve an element and do not change the cursor position. `nextIndex()` and `previousIndex()` also do not move the cursor, and do not throw `NoSuchElementException` merely because the result is `size()` or `-1`.

## 5. Example tracking indices during forward and backward traversal

```java
import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0

System.out.println(iterator.previous());      // An
System.out.println(iterator.nextIndex());     // 0
System.out.println(iterator.previousIndex()); // -1

System.out.println(iterator.next());          // An
System.out.println(iterator.next());          // Bình
System.out.println(iterator.next());          // Chi
System.out.println(iterator.hasNext());       // false
System.out.println(iterator.nextIndex());     // 3
System.out.println(iterator.previousIndex()); // 2
```

When creating the iterator at position `1`, the cursor lies between `An` and `Bình`. Calling `previous()` returns `An` and shifts the cursor to position `0`. At that point `previousIndex()` is `-1`, which merely indicates there is no element before the cursor; the method itself does not throw an exception. Only calling `previous()` at that position triggers `NoSuchElementException`.

## 6. Distinguishing movement exceptions from update exceptions

`ListIterator` also has `add`, `set`, and `remove`. These operations have their own state rules, so you should not lump all `ListIterator` errors into index and out-of-elements exceptions.

| Operation | Main rule | Common exceptions |
|---|---|---|
| `add(value)` | Inserts at cursor position; cursor ends up after the new element | `UnsupportedOperationException` if modification is not supported. |
| `set(value)` | Replaces the element most recently returned by `next()` or `previous()` | `IllegalStateException` if no valid movement occurred yet or state update disallows it; `UnsupportedOperationException` if modification is not supported. |
| `remove()` | Removes the element most recently returned by `next()` or `previous()` | `IllegalStateException` if no valid movement occurred yet or `add`/`remove` was already called after that movement; `UnsupportedOperationException` if modification is not supported. |

For example, calling `remove()` immediately after creating an iterator is neither an index error nor an end-of-elements error. It violates method call ordering, so the iterator throws `IllegalStateException` if the operation is supported. If the list forbids modification, a mutating operation may throw `UnsupportedOperationException` per the list's contract.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.remove(); // IllegalStateException: neither next() nor previous() called yet
```

## 7. Updating elements and cursor position

`set(value)` replaces the element most recently returned by `next()` or `previous()`. It does not move the cursor itself:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator();

String first = iterator.next(); // An
iterator.set(first.toUpperCase());

System.out.println(names); // [AN, Bình, Chi]
```

After `next()`, the most recently returned element is `An`, so `set()` can replace it. Calling `set()` right after creating the iterator, or after `add()` or `remove()` without a new `next()`/`previous()`, causes the iterator to throw `IllegalStateException`.

`add(value)` inserts the element at the cursor position. After insertion, the cursor lies after the new element; therefore `previous()` can return the newly inserted element, while `next()` continues with the element that originally stood after the insertion point:

```java
List<String> names = new ArrayList<>(List.of("An", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Bình");

System.out.println(names);          // [An, Bình, Chi]
System.out.println(iterator.previous()); // Bình
```

Understanding the cursor position prevents confusing whether `add()` inserts before or after the element already read. It always inserts at the current slot.

## 8. Checking boundaries before calling `next()` and `previous()`

When unsure where the iterator currently sits, use `hasNext()` or `hasPrevious()` to check:

```java
while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}

while (iterator.hasPrevious()) {
    String value = iterator.previous();
    System.out.println(value);
}
```

If you need to start from an index, validate the index against `0..size` before calling `listIterator(index)`. Example:

```java
static <E> ListIterator<E> iteratorAt(List<E> list, int index) {
    if (index < 0 || index > list.size()) {
        throw new IllegalArgumentException("index must be in [0, size]");
    }
    return list.listIterator(index);
}
```

In this example, the application API intentionally translates an invalid index into `IllegalArgumentException`. If `list.listIterator(index)` is called directly, Java throws `IndexOutOfBoundsException` per the `List` contract.

Do not catch `NoSuchElementException` to control a normal traversal loop. Use `hasNext()` or `hasPrevious()` to determine when to stop. This exception is useful to signal that a client called `next()` or `previous()` past a boundary, typically due to a missing check or unexpected iterator state change.

## 9. JUnit 5 tests for the exceptions

The following tests verify starting index range, bidirectional boundaries, and index values at the start/end of the list:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ListIteratorBoundaryTest {
    private List<String> names() {
        return new ArrayList<>(List.of("An", "Bình", "Chi"));
    }

    @Test
    void listIteratorAcceptsIndexAtBothEnds() {
        List<String> names = names();

        assertFalse(names.listIterator(0).hasPrevious());
        assertFalse(names.listIterator(names.size()).hasNext());
    }

    @Test
    void listIteratorRejectsIndexOutsideZeroThroughSize() {
        List<String> names = names();

        assertThrows(IndexOutOfBoundsException.class,
            () -> names.listIterator(-1));
        assertThrows(IndexOutOfBoundsException.class,
            () -> names.listIterator(names.size() + 1));
    }

    @Test
    void nextAndPreviousThrowWhenNoElementExistsInThatDirection() {
        List<String> names = names();
        ListIterator<String> atStart = names.listIterator(0);
        ListIterator<String> atEnd = names.listIterator(names.size());

        assertThrows(NoSuchElementException.class, atStart::previous);
        assertThrows(NoSuchElementException.class, atEnd::next);
    }

    @Test
    void indexMethodsReportBoundaryPositionsWithoutThrowing() {
        List<String> names = names();
        ListIterator<String> atStart = names.listIterator(0);
        ListIterator<String> atEnd = names.listIterator(names.size());

        assertEquals(0, atStart.nextIndex());
        assertEquals(-1, atStart.previousIndex());
        assertEquals(names.size(), atEnd.nextIndex());
        assertEquals(names.size() - 1, atEnd.previousIndex());
    }

    @Test
    void hasPreviousAndHasNextPreventBoundaryCalls() {
        List<String> names = names();
        ListIterator<String> iterator = names.listIterator();

        assertTrue(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertEquals("An", iterator.next());
        assertTrue(iterator.hasPrevious());
    }
}
```

The first test confirms that indices `0` and `size` are valid. The second test confirms that negative indices and indices greater than `size` throw `IndexOutOfBoundsException`. The third test confirms that `next()` and `previous()` report `NoSuchElementException` when there is no element in the corresponding direction. Finally, `nextIndex()` and `previousIndex()` still return `size` or `-1` at the boundaries rather than throwing an exception.

## 10. Quick reference table for error handling

| When encountering | Check | Correct takeaway |
|---|---|---|
| `listIterator(index)` throws `IndexOutOfBoundsException` | Is `index` within `[0, size]`? | Choose a position from the start to after the last element. |
| `next()` throws `NoSuchElementException` | Is `hasNext()` `true`? | Only call `next()` when an element remains ahead of the cursor. |
| `previous()` throws `NoSuchElementException` | Is `hasPrevious()` `true`? | Only call `previous()` when an element remains behind the cursor when moving backward. |
| `nextIndex()` returns `size` | Is the cursor at the end? | This is a valid value, not an error. |
| `previousIndex()` returns `-1` | Is the cursor at the start? | This is a valid value, not an error. |
| `set()` or `remove()` throws `IllegalStateException` | Was there a valid `next()`/`previous()`, with no `add`/`remove` in between? | Follow the state rules allowing updates. |
| `add`, `set`, or `remove` throws `UnsupportedOperationException` | Does the list support modification? | Use a modifiable collection or build a new result. |

## Key takeaways

`IndexOutOfBoundsException` is tied to an invalid starting index when calling `listIterator(index)`: the index must lie from `0` to `size`, inclusive of `size`. `NoSuchElementException` occurs when calling `next()` at the end or `previous()` at the start. `nextIndex()` can return `size` and `previousIndex()` can return `-1`; both are valid boundary values. Use `hasNext()` and `hasPrevious()` to check before moving, and distinguish boundary errors from `IllegalStateException` on update operations.
