# Iterating over a List and Distinguishing List Indices from Iterator State

In Java, `List<E>` allows element access by index, whereas `ListIterator<E>` traverses a list using a cursor positioned **between two elements**. A list index identifies the position of an element; an iterator cursor identifies the position where traversal will continue. The two concepts are related, but they are not the same.

If you confuse the iterator cursor with an element index, code can read the wrong element, skip an element after deletion or insertion, or repeat an element when switching between `next()` and `previous()`. Understanding cursor positioning is essential for using `ListIterator` correctly, especially when bidirectional traversal or modifying a list during iteration is required.

After this lesson, you will be able to:

- Distinguish an element index in a `List` from the cursor position of a `ListIterator`.
- Predict the results of `next()`, `previous()`, `nextIndex()`, and `previousIndex()`.
- Create an iterator starting at any index, including the position after the last element.
- Use `add()`, `remove()`, and `set()` without corrupting the traversal position.
- Choose an appropriate traversal approach for `ArrayList` or `LinkedList` and test edge cases.

## 1. Indices Point to Elements, Cursors Sit Between Elements

A list with `size()` elements uses indices from `0` to `size() - 1`. For example, the list `[A, B, C, D]` has four elements with indices `0`, `1`, `2`, and `3`.

`ListIterator` has five cursor positions for that list: before `A`, between `A` and `B`, between `B` and `C`, between `C` and `D`, and after `D`. This can be represented as follows:

```text
List:            [ A ]   [ B ]   [ C ]   [ D ]
Cursor:         ^       ^       ^       ^       ^
nextIndex():    0       1       2       3       4
previousIndex(): -1      0       1       2       3
```

A cursor at position `k` means:

- `next()` will return the element at index `k`, if `k < size()`.
- `previous()` will return the element at index `k - 1`, if `k > 0`.
- `nextIndex()` returns the index of the element that will be returned by `next()`.
- `previousIndex()` returns the index of the element that will be returned by `previous()`.

Therefore, valid element indices lie in `[0, size - 1]`, while valid cursor positions lie in `[0, size]`. `nextIndex()` can equal `size()` and `previousIndex()` can equal `-1`; those are valid results at the two ends of the list.

| Cursor position | `nextIndex()` | `previousIndex()` | Can call `next()`? | Can call `previous()`? |
| --- | ---: | ---: | --- | --- |
| Before the first element | 0 | -1 | Yes, if the list is non-empty | No |
| Between the first and second elements | 1 | 0 | Yes, if elements remain ahead | Yes |
| After the last element | `size()` | `size() - 1` | No | Yes, if the list is non-empty |

## 2. How `next()` and `previous()` Move the Cursor

Suppose the cursor is at position `1`, meaning between `A` and `B`:

```text
Before calling next():
[ A ]   ^   [ B ]   [ C ]
        cursor = 1

next() returns B:
[ A ]   [ B ]   ^   [ C ]
                cursor = 2

previous() returns B:
[ A ]   ^   [ B ]   [ C ]
        cursor = 1
```

`next()` returns the element immediately after the cursor and then moves the cursor one position to the right. `previous()` moves the cursor one position to the left and then returns the element immediately after that new position. Therefore, if you call `next()` and then immediately call `previous()` without modifying the list, both calls return the same element.

Example:

```java
List<String> names = Arrays.asList("A", "B", "C");
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.next()); // B
System.out.println(iterator.previous()); // B
System.out.println(iterator.nextIndex()); // 1
```

After the `previous()` call, the cursor returns to its original position. If you only look at the returned element value and forget that the cursor moves, it is easy to assume `previous()` picked a different element. Track the cursor position before and after each operation to predict traversal accurately.

## 3. Starting Traversal at an Arbitrary Index

`List` provides `listIterator()` to start at the beginning of the list and `listIterator(int index)` to start at a specified cursor position.

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung");

ListIterator<String> fromStart = names.listIterator();
ListIterator<String> fromMiddle = names.listIterator(2);
ListIterator<String> fromEnd = names.listIterator(names.size());
```

For the list above:

- `fromStart` places the cursor before `An`; `nextIndex()` is `0`.
- `fromMiddle` places the cursor before `Chi`; `nextIndex()` is `2`.
- `fromEnd` places the cursor after `Dung`; `nextIndex()` is `4`, `previousIndex()` is `3`.

The index passed to `listIterator(index)` is a cursor position, so the valid range is from `0` to `size()` (inclusive). A value of `size()` means starting after the last element. A negative value or a value greater than `size()` causes the method to throw `IndexOutOfBoundsException`.

Example of processing elements from the third position onward:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung");
ListIterator<String> iterator = names.listIterator(2);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Chi
// Dung
```

If you want to traverse backward from the end of the list, create an iterator at `size()` and call `previous()`:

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

## 4. A List Index Is Not Iterator State

`list.get(index)` accesses an element by its list index. It neither reads nor moves the cursor of an existing iterator. Conversely, `iterator.next()` retrieves the element at the cursor position and advances the cursor; it does not require client code to manage indices.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(names.get(1));      // Binh
System.out.println(iterator.next());   // An
System.out.println(iterator.nextIndex()); // 2
```

After `names.get(1)`, the iterator is still at the beginning of the list. The two access mechanisms operate independently. You should not use an external index variable to assume or mutate the internal state of an iterator.

This distinction also affects performance:

| Traversal method | `ArrayList` | `LinkedList` |
| --- | --- | --- |
| `get(i)` for each index in a loop | O(n) overall | Can be O(n²) overall because each access must walk nodes |
| Traversal with `Iterator` or `for-each` | O(n) overall | O(n) overall |
| Bidirectional traversal with `ListIterator` | O(n) overall | O(n) overall |
| Direct access to an arbitrary index | O(1) | O(n) |

With `LinkedList`, `ListIterator` can hold the node position and move forward or backward along links. If an algorithm requires sequential traversal, use an iterator instead of looping with `get(i)`.

## 5. Modifying a List During Traversal

`ListIterator` provides operations that update the list at the cursor position. They are designed to coordinate with the traversal state:

- `add(E e)` inserts an element at the cursor position. The new element sits before the element that `next()` will return and after the element that `previous()` will return. The cursor moves past the newly inserted element.
- `remove()` removes the last element returned by `next()` or `previous()`. Each movement allows at most one corresponding removal.
- `set(E e)` replaces the last element returned by `next()` or `previous()` without moving the cursor.

Example of trimming names and removing empty elements during traversal:

```java
List<String> names = new ArrayList<>(
    Arrays.asList(" An ", "Binh", "", "Chi ")
);
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    String normalized = name.trim();

    if (normalized.isEmpty()) {
        iterator.remove();
    } else {
        iterator.set(normalized);
    }
}

System.out.println(names); // [An, Binh, Chi]
```

Here, `next()` returns the element and positions the cursor after it. `set()` replaces the value at the position just read; `remove()` deletes the element just read and adjusts the cursor so that the next element is not skipped.

The direction of movement immediately before removal determines how the numeric cursor index is adjusted. If the last returned element came from `next()`, that element is to the left of the cursor; removing it shifts the cursor back by one numeric position. If the last returned element came from `previous()`, that element is to the right of the cursor; removing it leaves the cursor index unchanged, while the subsequent element shifts into that position.

### Cursor After Addition, Removal, and Replacement

Given the list `[A, B, C]` and the initial cursor before `B` (position `1`):

| Operation | List after operation | Cursor position after operation |
| --- | --- | --- |
| `add("X")` | `[A, X, B, C]` | After `X`, before `B` (position `2`) |
| `next()` returns `B`, then `remove()` | `[A, C]` | Before `C` (position `1`) |
| `next()` returns `B`, then `set("BB")` | `[A, BB, C]` | After `BB`, before `C` (position `2`) |

Note that `remove()` does not arbitrarily remove the element at `nextIndex()`. It removes the last returned element. This is an important difference between index-based operations like `list.remove(index)` and iterator-state-based operations like `iterator.remove()`.

## 6. State Rules of `ListIterator`

`remove()` and `set()` depend on the last returned element. They cannot be used simply because the cursor happens to be at some position.

- Before the first call to `next()` or `previous()`, no element has been returned yet; `remove()` and `set()` are invalid.
- After a call to `next()` or `previous()`, `set()` may be called to replace the element just returned.
- After that movement, `remove()` may be called to remove the element just returned.
- After calling `remove()` or `add()`, you cannot call `remove()` or `set()` based on the previous element; a new `next()` or `previous()` call is required.
- `set()` may be called multiple times after the same `next()` or `previous()` call, as long as neither `add()` nor `remove()` has been called in between.

Calling an operation in an invalid state throws `IllegalStateException`. In addition, some lists do not support updates; in that case, `add()`, `remove()`, or `set()` can throw `UnsupportedOperationException`.

Not every `List` is modifiable. `List.of(...)` creates an unmodifiable list; `Arrays.asList(...)` allows replacing elements with `set()` but does not allow adding or removing elements. If adding and removing are needed, create a new `ArrayList` as shown in the example.

## 7. External Modifications and Concurrent Traversal

For standard lists like `ArrayList` and `LinkedList`, directly modifying the list structure while an iterator is active can cause the iterator to fail-fast and throw `ConcurrentModificationException` on a subsequent operation.

Error-prone example:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("An")) {
        names.remove(name); // Structural modification outside the iterator
    }
}
```

If you need to remove the element being traversed, use `iterator.remove()` or `ListIterator.remove()`. If you need to insert at the current position, use `ListIterator.add()`. This lets the iterator adjust its own state to match the operation.

Fail-fast is only a best-effort bug-detection mechanism; it is not a lock and does not guarantee thread safety under concurrent access. If one thread modifies a list while another traverses it, synchronize the operations or choose a concurrent data structure with an appropriate traversal policy. `hasNext()` returning `true` does not lock the list to guarantee that a subsequent `next()` will succeed.

## 8. Testing Indices and Cursor State

Good tests should assert both the returned element and the cursor position after each operation. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorPositionTest {
    @Test
    void nextVaPreviousDiChuyenConTro() {
        List<String> list = Arrays.asList("A", "B", "C");
        ListIterator<String> iterator = list.listIterator(1);

        assertEquals(1, iterator.nextIndex());
        assertEquals(0, iterator.previousIndex());
        assertEquals("B", iterator.next());
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void coTheBatDauTaiCuoiDanhSach() {
        List<String> list = Arrays.asList("A", "B");
        ListIterator<String> iterator = list.listIterator(list.size());

        assertFalse(iterator.hasNext());
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("B", iterator.previous());
        assertEquals("A", iterator.previous());
        assertFalse(iterator.hasPrevious());
    }

    @Test
    void addVaRemoveCapNhatConTroDungCach() {
        List<String> list = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = list.listIterator(1);

        iterator.add("X");
        assertEquals(Arrays.asList("A", "X", "B", "C"), list);
        assertEquals(2, iterator.nextIndex());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("A", "X", "C"), list);
        assertEquals("C", iterator.next());
    }

    @Test
    void setThayPhanTuGanNhatMaKhongDiChuyenConTro() {
        List<String> list = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = list.listIterator();

        assertEquals("A", iterator.next());
        int cursorBeforeSet = iterator.nextIndex();
        iterator.set("AA");

        assertEquals(Arrays.asList("AA", "B"), list);
        assertEquals(cursorBeforeSet, iterator.nextIndex());
    }

    @Test
    void thaoTacSaiTrangThaiBiTuChoi() {
        List<String> list = new ArrayList<>(Arrays.asList("A"));
        ListIterator<String> iterator = list.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));

        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("Y"));
    }

    @Test
    void danhSachRongKhongCoPhanTuDeDuyet() {
        List<String> list = new ArrayList<>();
        ListIterator<String> iterator = list.listIterator();

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertEquals(0, iterator.nextIndex());
        assertEquals(-1, iterator.previousIndex());
    }
}
```

In addition to the tests above, verify that `listIterator(-1)` and `listIterator(size() + 1)` throw `IndexOutOfBoundsException`, test traversing a single-element list, and test list modification outside the iterator according to the collection's contract. When testing `ListIterator`, do not merely compare the final contents of the list; assert `nextIndex()` and `previousIndex()` to catch cursor-shift bugs.

## 9. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Treating `nextIndex()` as the index of the last read element | Easy to read or remove the wrong element | Remember it is the index of the element that `next()` will return |
| Assuming the cursor only has positions from `0` to `size() - 1` | Missing the valid position after the last element | Allow the cursor to be at position `size()` |
| Calling `previous()` and thinking the cursor did not change | Can repeat or skip elements during bidirectional traversal | Update your cursor mental model after every movement |
| Calling `list.remove(index)` while an iterator is running | Can trigger the fail-fast iterator | Use `iterator.remove()` or `ListIterator.remove()` |
| Calling `get(i)` repeatedly on a `LinkedList` | Can incur O(n²) total cost | Traverse using an iterator |
| Calling `remove()` or `set()` when no element has been returned yet | Throws `IllegalStateException` | Call `next()` or `previous()` first |
| Assuming every `List` is modifiable | Can throw `UnsupportedOperationException` | Check the list's modifiability and choose an appropriate implementation |

When working with `List`, treat an index as the address of an element and treat the `ListIterator` cursor as the boundary between the traversed portion and the untraversed portion. `next()` and `previous()` move that boundary; `nextIndex()` and `previousIndex()` describe the two elements on either side; and `add()`, `remove()`, and `set()` update the list according to the traversal state. Grasping this relationship enables accurate bidirectional traversal and list modification.
