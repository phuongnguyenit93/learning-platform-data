# Testing `ListIterator` Direction Changes, Cursor Indices, and `add`/`set`/`remove` Sequences

In the **Iterator** design pattern, client code traverses elements through an interface without needing to know how the collection stores data. Java provides `Iterator` for unidirectional traversal and `ListIterator` specifically for `List` when you need to move forward, move backward, inspect cursor indices, or modify the list at the current traversal position. To use `ListIterator` accurately, you need to understand that the cursor sits between two elements and how each `add`, `set`, and `remove` operation changes the validity state of subsequent operations.

After this lesson, you will be able to:

- Describe the cursor position of `ListIterator` before and after `next()` or `previous()`.
- Compute `nextIndex()` and `previousIndex()` accurately at the start, middle, and end of a list.
- Predict the insertion position and cursor adjustment after `add()` or `remove()`.
- Determine whether a sequence of `add()`, `set()`, and `remove()` calls is valid or causes `IllegalStateException`.
- Write tests for direction changes, indices, edge cases, and unsupported operations.

## 1. The Cursor Sits Between Elements

`ListIterator<E>` extends `Iterator<E>` for lists. In addition to `hasNext()` and `next()`, it provides `hasPrevious()` and `previous()` for reverse traversal; `nextIndex()` and `previousIndex()` to inspect indices; and `add()`, `set()`, and `remove()` to modify the list at the iterator's position.

The most important point is that **the cursor does not point directly at an element**. It sits between two elements. Given the list:

```text
Index:        0       1       2
List:        [A]     [B]     [C]
             ^       ^       ^       ^
Position:    0       1       2       3
```

With `n` elements, there are `n + 1` cursor positions: before the first element, between each pair of elements, and after the last element. If the cursor is currently at position `c`:

- `nextIndex()` returns `c`, which is the index of the element that `next()` will return. If the cursor is at the end of the list, this value equals `size()`.
- `previousIndex()` returns `c - 1`, which is the index of the element that `previous()` will return. If the cursor is at the beginning of the list, this value is `-1`.
- `hasNext()` and `hasPrevious()` only check whether movement is possible; they do not move the cursor.
- `nextIndex()` and `previousIndex()` also only read state; they do not change the cursor.

You can create an iterator at a specific position via `list.listIterator(index)`. Valid indices lie in the inclusive range from `0` to `list.size()`. The cursor is placed right before the element at `index`; if `index == size()`, the cursor sits after the last element. Indices outside this range cause `IndexOutOfBoundsException`.

## 2. Changing Direction Without Skipping Elements

`next()` returns the element immediately after the cursor and shifts the cursor right by one position. `previous()` returns the element immediately before the cursor and shifts the cursor left by one position. Therefore, reversing direction right after a move returns the exact element just returned:

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> it = names.listIterator();

System.out.println(it.next());       // An; cursor at position 1
System.out.println(it.previous());   // An; cursor back at position 0
System.out.println(it.next());       // An; cursor at position 1 again
```

The table below tracks the state of the same list. `c` is the cursor position, and the two indices are the API return values after each step.

| Operation | Returned element | `c` after operation | `previousIndex()` | `nextIndex()` |
|---|---|---:|---:|---:|
| Create iterator at start | — | 0 | -1 | 0 |
| `next()` | `A` | 1 | 0 | 1 |
| `next()` | `B` | 2 | 1 | 2 |
| `previous()` | `B` | 1 | 0 | 1 |
| `previous()` | `A` | 0 | -1 | 0 |

At the start of the list, calling `previous()` throws `NoSuchElementException`. At the end of the list, calling `next()` also throws this exception. Check with `hasPrevious()` or `hasNext()` before moving if the current position is not yet guaranteed.

## 3. Rules of `add()`, `set()`, and `remove()`

The three list-modifying operations have different rules. `ListIterator` remembers the element most recently returned by `next()` or `previous()`; we can call that the *last returned element*. `set()` and `remove()` act on this element, while `add()` inserts at the cursor.

### `add(element)`: Insert Before the Next Element

`add(element)` inserts a new element immediately before the element that `next()` would return, i.e., at the current cursor position. After insertion, the cursor shifts right to sit after the new element. Calling `add()` also revokes permission to act on the previously returned element: `next()` or `previous()` must be called before a subsequent `set()` or `remove()`.

For example, the list is `[A, B, C]` and the cursor is at position `1` (right before `B`):

```java
it.add("X");
// List:   [A, X, B, C]
// Cursor: [A] [X] | [B] [C]
// nextIndex() == 2, previousIndex() == 1
```

Immediately after `add()`, calling `remove()` or `set()` will throw `IllegalStateException` because no valid element has been returned since the insertion. However, `previous()` now returns `X`; after that move, `set()` or `remove()` can act on `X`.

### `set(element)`: Replace the Element Just Returned

`set(element)` replaces the element most recently returned by `next()` or `previous()`. This operation does not move the cursor. It is valid when neither `add()` nor `remove()` has been called since the most recent `next()` or `previous()` call.

You can call `set()` multiple times consecutively to replace the same element. After `set()`, the most recently returned element is still that element, so `remove()` can still remove it. A new `next()` or `previous()` call shifts operational permission to the newly returned element.

### `remove()`: Remove the Element Just Returned

`remove()` deletes the element most recently returned by `next()` or `previous()`. Each move permits at most one `remove()` call for the returned element. After removal, permission to call `set()` or `remove()` is cleared until the iterator moves again.

The cursor position after removal depends on the last movement direction:

- If the element was returned by `next()`, the cursor already sat immediately after that element. Removing the element decreases the cursor by one position so it still sits in the gap before the following element.
- If the element was returned by `previous()`, the cursor already sat immediately before that element. Removing the element leaves the cursor index unchanged.

Example with `[A, B, C]`:

```java
ListIterator<String> it = names.listIterator();
it.next();       // Returns A; cursor = 1
it.remove();     // Removes A; cursor = 0, list [B, C]

it = names.listIterator(names.size());
it.previous();   // Returns C; cursor = 1
it.remove();     // Removes C; cursor still = 1, list [B]
```

## 4. State Table of Operation Sequences

This table summarizes the key precondition of each method. `next()` or `previous()` sets the last returned element to the new element; `add()` and `remove()` clear that state. `set()` does not clear this state.

| Call sequence | Valid? | Explanation |
|---|---|---|
| `next(); set(x);` | Yes | `next()` returned an element to replace. |
| `previous(); remove();` | Yes | `previous()` returned an element to remove. |
| `next(); set(x); set(y);` | Yes | Can repeatedly replace the just-returned element. |
| `next(); set(x); remove();` | Yes | `set()` does not revoke permission to remove the just-returned element. |
| `next(); remove(); remove();` | No | The first `remove()` already removed the element and consumed removal permission. |
| `next(); remove(); set(x);` | No | After `remove()`, no valid element remains for `set()`. |
| `next(); add(x); remove();` | No | `add()` has not returned any element to remove. |
| `next(); add(x); set(y);` | No | Need `next()` or `previous()` after `add()` before `set()`. |
| `add(x); previous(); remove();` | Yes | `previous()` returns the just-inserted element, which can then be removed. |
| `add(x); previous(); set(y);` | Yes | `previous()` returns the just-inserted element, which can then be replaced. |

Invalid calls caused by the last-returned-element state usually throw `IllegalStateException`. Additionally, a collection may not support one or more modification operations; in that case, the corresponding call throws `UnsupportedOperationException`, even when iterator state permits the call.

## 5. Example Tracing an `add`/`set`/`remove` Sequence

The following example shows the cursor and list after each operation. The initial list is `[A, B, C]`, and the iterator is placed before `B`:

```java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> it = values.listIterator(1);

it.add("X");
// [A, X, B, C], cursor after X (position 2)

String inserted = it.previous();
// inserted == "X", cursor before X (position 1)

it.set("Y");
// [A, Y, B, C], cursor unchanged

it.remove();
// [A, B, C], removes Y; cursor remains at position 1

String next = it.next();
// next == "B", cursor at position 2

it.set("b");
// [A, b, C]
```

Here `remove()` after `set()` is valid because `set()` does not consume removal permission. After `remove()`, the iterator must move to obtain a new valid element for `set()` or `remove()`.

## 6. Writing Tests for the `ListIterator` Contract

You should test the resulting list, the returned element, and both cursor indices. Checking only the final list can miss off-by-one cursor bugs; checking only return values can miss structural update bugs.

Example using JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ListIteratorContractTest {
    @Test
    void directionChangesAndIndicesStayConsistent() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        ListIterator<String> it = values.listIterator();

        assertEquals(-1, it.previousIndex());
        assertEquals(0, it.nextIndex());
        assertEquals("A", it.next());
        assertEquals(0, it.previousIndex());
        assertEquals(1, it.nextIndex());
        assertEquals("A", it.previous());
        assertEquals(-1, it.previousIndex());
        assertEquals(0, it.nextIndex());
        assertEquals("A", it.next());
    }

    @Test
    void addSetAndRemoveUpdateTheCursorAndList() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        ListIterator<String> it = values.listIterator(1);

        it.add("X");
        assertEquals(List.of("A", "X", "B", "C"), values);
        assertEquals(1, it.previousIndex());
        assertEquals(2, it.nextIndex());

        assertEquals("X", it.previous());
        it.set("Y");
        it.remove();
        assertEquals(List.of("A", "B", "C"), values);
        assertEquals(1, it.nextIndex());

        assertEquals("B", it.next());
        it.set("b");
        assertEquals(List.of("A", "b", "C"), values);
    }

    @Test
    void invalidMutationSequencesAndBoundaryMovesThrow() {
        List<String> values = new ArrayList<>(List.of("A"));
        ListIterator<String> it = values.listIterator();

        assertThrows(IllegalStateException.class, it::remove);
        assertThrows(IllegalStateException.class, () -> it.set("X"));
        assertEquals("A", it.next());
        it.remove();
        assertThrows(IllegalStateException.class, it::remove);
        assertThrows(IllegalStateException.class, () -> it.set("X"));
        assertThrows(NoSuchElementException.class, it::next);
        assertThrows(NoSuchElementException.class, it::previous);
    }
}
```

Tests should add the following cases depending on the actual collection and algorithm:

- Empty list: `nextIndex()` is `0`, `previousIndex()` is `-1`, both `hasNext()` and `hasPrevious()` are `false`.
- Iterator at index `0`, in the middle of the list, and at index `size()`.
- Single element; removing that element after `next()` and after `previous()`.
- Adding at the start, middle, and end; confirming `nextIndex()` increments after `add()`.
- Calling `set()` multiple times; calling `set()` after `add()` or `remove()` without moving.
- Calling `remove()` twice after one move; calling `remove()` before `next()` or `previous()`.
- Calling `next()` at the end, `previous()` at the start, and creating an iterator with an out-of-bounds index.
- Using a collection that does not support `add`, `set`, or `remove` to confirm `UnsupportedOperationException` for that operation.

## 7. External Modification and Iterator Limitations

While an iterator is traversing, structural changes should be made through the iterator itself. If other code calls `list.add()` or `list.remove()`, changing the list structure while the iterator is active, fail-fast implementations such as `ArrayList` may throw `ConcurrentModificationException` on a subsequent iterator operation.

Fail-fast is only a best-effort bug-detection mechanism. You must not rely on reliably receiving an exception to coordinate multiple threads; `ListIterator` of standard collections does not provide synchronization on its own. If data must be shared across multiple threads, choose an appropriate synchronization mechanism or data structure for the access model.

Modification operations are also optional according to the collection contract. `ArrayList` supports `add`, `set`, `remove`; `List.of(...)` returns an unmodifiable list; `Arrays.asList(...)` has fixed size, allowing `set()` while disallowing size changes via `add()` or `remove()`. Therefore, before writing mutation tests, identify the implementation in use and which operations it supports.

## 8. Checklist When Reading or Implementing `ListIterator`

When analyzing a sequence of calls, ask in order:

1. Which position in `0..size()` is the cursor currently at?
2. Which element will `next()` or `previous()` return next?
3. Was the most recent move `next()` or `previous()`?
4. Since that move, has `add()` or `remove()` occurred? If so, `set()` and `remove()` are currently invalid until the next move.
5. If `add()` or `remove()` just occurred, how were the cursor and indices updated?
6. Does the collection support the modification operation being called?

`ListIterator` allows bidirectional traversal and list modification right at the cursor position, yet operations must obey a clear state contract. Model the cursor as a gap between two elements, check indices after every step, and test both valid and invalid sequences. This approach prevents bugs such as skipping elements, deleting the wrong position, and calling `set()` or `remove()` when the iterator has no valid element to act upon.
