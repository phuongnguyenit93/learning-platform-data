# Incorrect lastReturned State After remove(), add(), or Direction Changes

A `ListIterator` does not just store the current traversal position. It also has to remember which element was just returned so it can decide whether `remove()` or `set()` is valid. This state is commonly represented by a `lastReturned` variable (an index or a reference to the node just returned).

Many iterator bugs occur when the cursor is updated properly but `lastReturned` is forgotten, or when both variables are updated using the same rule even though `next()`, `previous()`, `remove()`, and `add()` have different effects. The consequences can include removing the wrong element, skipping the next element, allowing `remove()` twice, or allowing `set()` after `add()`.

This lesson analyzes the state model of `ListIterator`, builds an index-based implementation, traces each state transition, and establishes tests for error-prone operation sequences.

## 1. Distinguishing cursor and lastReturned

Imagine a list containing the elements:

~~~text
index:    0    1    2
        +----+----+----+
        | A  | B  | C  |
        +----+----+----+
~~~

`cursor` is the position sitting between elements. It indicates the position that the next `next()` call will read. `previous()` reads the element immediately before the cursor.

- `next()` returns the element at `cursor`, then increments the cursor by one.
- `previous()` decrements the cursor by one, then returns the element at the new cursor.
- `lastReturned` stores the position of the element most recently returned by `next()` or `previous()`.
- `lastReturned = -1` indicates there is currently no valid element eligible for `remove()` or `set()`.

Example with the list `[A, B, C]`:

| Operation | Returned element | cursor after operation | lastReturned |
|---|---|---:|---:|
| Create iterator at start | — | 0 | -1 |
| `next()` | A | 1 | 0 |
| `next()` | B | 2 | 1 |
| `previous()` | B | 1 | 1 |
| `previous()` | A | 0 | 0 |

Note that `previous()` updates `lastReturned` to the element it just returned. Do not retain the index from an earlier `next()` call once the traversal direction has changed.

In an index-based model, `lastReturned` is the index of the element in the current list. In a linked list, implementations typically store a reference to the node just returned; the operation validity rules remain the same, though pointer adjustments differ.

## 2. Validity Rules for remove(), set(), and add()

The `ListIterator` contract specifies:

- `remove()` is valid only after a successful `next()` or `previous()` call, and before another `remove()` or `add()` operation consumes that right.
- `set(E)` is valid only after a successful `next()` or `previous()` call, provided neither `remove()` nor `add()` has been called since that return.
- `add(E)` inserts an element at the cursor. After adding, the cursor sits after the new element, and the right to call `remove()` or `set()` based on the previously returned element is invalidated.
- Both `next()` and `previous()` replace `lastReturned` with the element returned by that call itself.

The state can be described using two components:

| Component | Meaning |
|---|---|
| `cursor` | Boundary between the traversed portion and the untraversed portion |
| `lastReturned` | Most recent element that `remove()` or `set()` can act upon |

The simple condition to allow `remove()` and `set()` is `lastReturned >= 0`. After `remove()` or `add()`, set `lastReturned = -1`. After `set()`, keep `lastReturned` unchanged because the just-returned element can still be replaced again.

## 3. Updating State After Each Operation

### next()

Suppose the cursor is at position `i`:

1. If `i` equals the list size, throw `NoSuchElementException`.
2. Save `i` into `lastReturned`.
3. Increment cursor to `i + 1`.
4. Return the element at `i`.

~~~java
lastReturned = cursor;
return elements.get(cursor++);
~~~

### previous()

If the cursor is at position `i`, the element to return lies at `i - 1`:

1. If cursor equals 0, throw `NoSuchElementException`.
2. Decrement cursor by one.
3. Assign the new cursor to `lastReturned`.
4. Return the element at the new cursor.

~~~java
int index = --cursor;
lastReturned = index;
return elements.get(index);
~~~

A common bug is assigning `lastReturned = cursor` before decrementing the cursor. Then `lastReturned` points to the element after the one just returned. A subsequent `remove()` call may remove the wrong element.

### remove()

`remove()` removes the exact element just returned. After removal, the cursor needs adjustment depending on the element's position:

~~~java
if (lastReturned < 0) {
    throw new IllegalStateException();
}

elements.remove(lastReturned);
if (lastReturned < cursor) {
    cursor--;
}
lastReturned = -1;
~~~

The `lastReturned < cursor` condition handles both directions:

- After `next()`, the cursor sits after the returned element. Removing that element shifts subsequent elements left, so the cursor must be decremented.
- After `previous()`, the cursor sits immediately before the returned element. Removing that element does not require decrementing the cursor.

If you always decrement the cursor after `remove()`, removing after `previous()` can move the iterator back by an extra position. If you never decrement the cursor, removing after `next()` can skip the next element.

After removal, set `lastReturned = -1`. Otherwise, a subsequent `remove()` call could delete the next element at the same index without a fresh `next()` or `previous()`.

### add()

`add(E)` inserts the element right at the cursor:

~~~java
elements.add(cursor, element);
cursor++;
lastReturned = -1;
~~~

The cursor increments because the new element is inserted before the position `next()` will read. `lastReturned` must be invalidated because after `add()` there is no longer an element returned by a most recent read operation for `remove()` or `set()` to act upon.

After `add()`, calling `previous()` will return the newly inserted element; calling `next()` will return the element that was at the cursor position before insertion. Both read calls re-establish `lastReturned`.

### set()

`set(E)` replaces the most recently returned element without moving the cursor and without changing list structure:

~~~java
if (lastReturned < 0) {
    throw new IllegalStateException();
}
elements.set(lastReturned, element);
~~~

`set()` does not reset `lastReturned`. Therefore, an iterator can invoke `set()` multiple times on the same element as long as neither `remove()` nor `add()` has been called and no new `next()` or `previous()` call has occurred.

## 4. Tracing Error-Prone Operation Sequences

### Removing after next()

With `[A, B, C]`, starting at the beginning:

| Step | Operation | List | cursor | lastReturned |
|---|---|---|---:|---:|
| 1 | Create iterator | `[A, B, C]` | 0 | -1 |
| 2 | `next()` returns A | `[A, B, C]` | 1 | 0 |
| 3 | `remove()` | `[B, C]` | 0 | -1 |
| 4 | `next()` returns B | `[B, C]` | 1 | 0 |

After removing A, B shifts from index 1 to 0. The cursor must also move back to 0 so the next `next()` returns B.

### Removing after previous()

Starting at the end of list `[A, B, C]`, cursor equals 3:

| Step | Operation | List | cursor | lastReturned |
|---|---|---|---:|---:|
| 1 | `previous()` returns C | `[A, B, C]` | 2 | 2 |
| 2 | `remove()` | `[A, B]` | 2 | -1 |
| 3 | `previous()` returns B | `[A, B]` | 1 | 1 |

At step 2, cursor remains 2. The list after removal has two elements and the cursor sits at the end of the list. If cursor were decremented unconditionally, the next `previous()` would return A, skipping B.

### Changing direction then removing

Changing direction does not by itself revoke the right to remove. The element returned by the most recent read operation is the one eligible for removal:

~~~text
List: [A, B, C], cursor = 0
next()     -> returns A, cursor = 1, lastReturned = 0
next()     -> returns B, cursor = 2, lastReturned = 1
previous() -> returns B, cursor = 1, lastReturned = 1
remove()   -> removes B, list [A, C], cursor = 1, lastReturned = -1
next()     -> returns C
~~~

`previous()` just returned B, so `remove()` removes B. If an implementation kept `lastReturned = 0` from the first `next()`, it would remove A instead of B.

### next() then previous(), or previous() then next()

Two consecutive direction-reversing calls can return the same element:

- `next()` returns A, then `previous()` returns A again.
- `previous()` returns B, then `next()` returns B again.

Each operation must update `lastReturned` to the index of the element it returned itself. After a direction reversal, `remove()` or `set()` still acts on the most recently returned element.

### add() then remove() or set()

`add()` sets `lastReturned = -1`. Therefore:

~~~java
iterator.next();
iterator.add(newValue);
iterator.remove(); // IllegalStateException
iterator.set(replacement); // IllegalStateException
~~~

To remove or replace an element after adding, you must call `next()` or `previous()` to re-establish the last returned element. Do not preserve modification rights from the element returned before `add()`.

## 5. Illustrative Index-Based Implementation

The class below implements `ListIterator<E>` over a `List<E>`. It focuses on demonstrating cursor and `lastReturned` rules; the list is assumed to be modified only through this iterator while the iterator is active. Checking for external structural modification is covered in the next section.

~~~java
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class CursorListIterator<E> implements ListIterator<E> {
    private final List<E> elements;
    private int cursor;
    private int lastReturned = -1;

    public CursorListIterator(List<E> elements) {
        this(elements, 0);
    }

    public CursorListIterator(List<E> elements, int startIndex) {
        this.elements = Objects.requireNonNull(elements, "elements");
        if (startIndex < 0 || startIndex > elements.size()) {
            throw new IndexOutOfBoundsException(
                    "startIndex: " + startIndex);
        }
        this.cursor = startIndex;
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        lastReturned = cursor;
        return elements.get(cursor++);
    }

    @Override
    public boolean hasPrevious() {
        return cursor > 0;
    }

    @Override
    public E previous() {
        if (!hasPrevious()) {
            throw new NoSuchElementException();
        }
        int index = --cursor;
        lastReturned = index;
        return elements.get(index);
    }

    @Override
    public int nextIndex() {
        return cursor;
    }

    @Override
    public int previousIndex() {
        return cursor - 1;
    }

    @Override
    public void remove() {
        checkLastReturned();
        elements.remove(lastReturned);
        if (lastReturned < cursor) {
            cursor--;
        }
        lastReturned = -1;
    }

    @Override
    public void set(E element) {
        checkLastReturned();
        elements.set(lastReturned, element);
    }

    @Override
    public void add(E element) {
        elements.add(cursor, element);
        cursor++;
        lastReturned = -1;
    }

    private void checkLastReturned() {
        if (lastReturned < 0) {
            throw new IllegalStateException(
                    "No element is eligible for remove() or set()");
        }
    }
}
~~~

This implementation is suitable for studying the algorithm on indexed lists. For `ArrayList`, index-based access is efficient. For `LinkedList`, `get(index)` may have to walk many nodes; a dedicated linked-list iterator should keep the next node and the last returned node to avoid repeated indexed lookups.

Do not use this illustrative implementation when other code may structurally modify `elements` while the iterator is active. In that situation, cursor and `lastReturned` can become stale. Production collections need structural version checks or mutation-access control.

## 6. Fail-Fast When the Collection Is Modified Externally

An index-based iterator can check the collection's `modCount`. When the iterator is created, it saves the current version into `expectedModCount`. Every read or mutation operation checks both values:

~~~java
private void checkForComodification() {
    if (expectedModCount != owner.modCount) {
        throw new ConcurrentModificationException();
    }
}
~~~

When the iterator itself calls `remove()` or `add()`, the collection increments `modCount`; the iterator must update `expectedModCount` accordingly. If another component adds or removes elements, `modCount` changes while `expectedModCount` stays the same, so the next iterator operation can throw `ConcurrentModificationException`.

Do not increment the structural version when only calling `set()` to replace a value at a position if `modCount` is defined to track structural changes only. Replacing an element does not shift the cursor or indices of other elements.

Fail-fast is a bug-detection mechanism for single-threaded usage or external modifications; it is not a synchronization mechanism and does not guarantee catching all race conditions. If concurrent traversal is needed, choose a collection with an appropriate concurrency policy or create a snapshot.

## 7. Common Anti-Patterns

| Anti-pattern | Consequence | Correct rule |
|---|---|---|
| `previous()` does not update `lastReturned` | `remove()` or `set()` acts on the element from the previous read | Every `next()` and `previous()` records the element just returned |
| Assigning `lastReturned = cursor` before decrementing cursor in `previous()` | Points to the next element, risking wrong removal | Decrement cursor first, then store the new index |
| `remove()` always decrements cursor | Removing after `previous()` may step back an extra element | Decrement only when `lastReturned < cursor` |
| `remove()` does not decrement cursor after `next()` | The element right after the removed one may be skipped | Adjust cursor when the removed element was before cursor |
| Not setting `lastReturned = -1` after `remove()` | Allows removing twice without a new read | Invalidate state after successful removal |
| `add()` keeps the old `lastReturned` | `remove()` or `set()` can act on an element that is no longer valid | After add(), increment cursor and reset lastReturned to -1 |
| `set()` invalidates `lastReturned` | Prevents replacing the just-returned element again even though the contract allows it | Preserve lastReturned after set() |
| `hasNext()` or `hasPrevious()` mutates state | Simply checking traversal capability drops elements or alters mutation rights | Both methods only return a boolean |
| Using indices on a linked list | Each `get(index)` may cost O(n) | Use node pointers suited to the structure |
| Not checking external modifications | Stale indices may point to wrong elements after list changes | Use modCount/expectedModCount or a snapshot |

## 8. Test Matrix for lastReturned State

A test suite that merely iterates from start to end of a list is not enough to verify `ListIterator`. Sequences of operations must be tested because bugs often appear only after reversing direction or mutating data.

| Operation sequence | Outcome to verify |
|---|---|
| `remove()` immediately after creating iterator | `IllegalStateException` |
| `set()` immediately after creating iterator | `IllegalStateException` |
| `next(); remove()` | Removes the returned element; cursor moves back by one |
| `previous(); remove()` | Removes the returned element; cursor stays at position |
| `next(); previous(); remove()` | Removes the element returned by `previous()` |
| `previous(); next(); remove()` | Removes the element returned by `next()` |
| `next(); remove(); remove()` | Second remove throws `IllegalStateException` |
| `next(); add(X); remove()` | `IllegalStateException` |
| `next(); add(X); set(Y)` | `IllegalStateException` |
| `next(); set(X); set(Y)` | Both set calls replace the valid element |
| `next(); add(X); previous()` | previous returns the newly added element |
| `previous(); add(X); next()` | next returns the element that stood after the insertion point |
| External structural modification | Iterator fails fast or follows published snapshot policy |

### JUnit 5 Example

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorStateTest {

    private List<String> values() {
        return new ArrayList<>(Arrays.asList("A", "B", "C"));
    }

    @Test
    void removeSauNextDieuChinhCursor() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", it.next());
    }

    @Test
    void removeSauPreviousKhongLuiCursorThemLanNua() {
        List<String> values = values();
        ListIterator<String> it =
                new CursorListIterator<>(values, values.size());

        assertEquals("C", it.previous());
        it.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", it.previous());
    }

    @Test
    void doiHuongCapNhatLastReturned() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        assertEquals("B", it.next());
        assertEquals("B", it.previous());
        it.remove();

        assertEquals(Arrays.asList("A", "C"), values);
        assertEquals("C", it.next());
    }

    @Test
    void previousRoiNextXoaPhanTuVuaDuocNextTraVe() {
        List<String> values = values();
        ListIterator<String> it =
                new CursorListIterator<>(values, 2);

        assertEquals("B", it.previous());
        assertEquals("B", it.next());
        it.remove();

        assertEquals(Arrays.asList("A", "C"), values);
        assertEquals("C", it.next());
    }

    @Test
    void addVoHieuHoaQuyenRemoveVaSet() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.add("X");

        assertEquals(Arrays.asList("A", "X", "B", "C"), values);
        assertThrows(IllegalStateException.class, it::remove);
        assertThrows(
                IllegalStateException.class,
                () -> it.set("Y"));
        assertEquals("B", it.next());
    }

    @Test
    void setCoTheLapLaiChoPhanTuVuaTraVe() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.set("A1");
        it.set("A2");

        assertEquals("A2", values.get(0));
        assertEquals("B", it.next());
    }

    @Test
    void removeHaiLanLienTiepKhongHopLe() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.remove();

        assertThrows(IllegalStateException.class, it::remove);
        assertEquals(Arrays.asList("B", "C"), values);
    }

    @Test
    void addTaiCursorVaDuyetLaiTheoHaiHuong() {
        List<String> values = values();
        ListIterator<String> it =
                new CursorListIterator<>(values, 1);

        it.add("X");

        assertEquals(Arrays.asList("A", "X", "B", "C"), values);
        assertEquals("X", it.previous());
        assertEquals("X", it.next());
        assertEquals(2, it.nextIndex());
        assertEquals(1, it.previousIndex());
    }

    @Test
    void cursorBanDauNamTrongKhoangHopLe() {
        List<String> values = values();

        assertThrows(
                IndexOutOfBoundsException.class,
                () -> new CursorListIterator<>(values, -1));
        assertThrows(
                IndexOutOfBoundsException.class,
                () -> new CursorListIterator<>(values, 4));
    }
}
~~~

In the examples above, each test verifies both the list after the operation and the next returned element. Checking only the list size can miss cursor bugs: the list may have had the right element count removed while the iterator still skips or repeats an element.

## 9. How to Review an Implementation

When reviewing a custom iterator implementation, trace state after each call rather than reading each method in isolation:

1. After `next()`, does `lastReturned` point to the exact element just returned?
2. After `previous()`, is the cursor decremented before recording `lastReturned`?
3. After `remove()`, is the cursor adjusted according to the relationship between `lastReturned` and cursor?
4. After `remove()` or `add()`, has `lastReturned` been invalidated?
5. After `set()`, does `lastReturned` remain valid?
6. Do `hasNext()` and `hasPrevious()` leave both cursor and `lastReturned` unchanged?
7. Are external structural modifications detected or handled per contract?

Write tests using deliberate operation sequences: forward reads, backward reads, direction changes, removals, additions, then reading again. These sequences expose state bugs faster than a simple loop.

## 10. Key Rules to Remember

- `cursor` represents the position between elements; `lastReturned` represents the most recently read element.
- Both `next()` and `previous()` update `lastReturned`.
- `remove()` decrements the cursor only when the removed element lies before the cursor.
- `remove()` and `add()` invalidate `lastReturned`; `set()` preserves this state.
- Reversing direction does not consume the `remove()` or `set()` right by itself, but the new read must replace the remembered element.
- Do not allow external structural modifications without an explicit detection or synchronization policy.

A correct `ListIterator` does more than return the right element on the next read. It must also accurately maintain mutation rights on the just-returned element across every sequence of `next()`, `previous()`, `remove()`, `set()`, and `add()`.
