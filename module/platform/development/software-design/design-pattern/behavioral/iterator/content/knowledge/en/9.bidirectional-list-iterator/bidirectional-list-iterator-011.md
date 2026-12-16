# Interaction Between add(), remove(), set(), and IllegalStateException

## Objectives

After this lesson, you can:

- Describe the cursor position of `ListIterator<E>` and how `next()` and `previous()` move the cursor.
- Explain when `add()`, `remove()`, and `set()` are permitted to be called.
- Predict which calls throw `IllegalStateException` after each sequence of operations.
- Distinguish the iterator state after adding, removing, or replacing an element.
- Use `ListIterator<E>` to modify a list during traversal without desynchronizing position.
- Test state rules and recognize when an implementation does not support mutation operations.

## ListIterator manages a cursor positioned between two elements

`ListIterator<E>` extends `Iterator<E>` and is designed for lists. Besides `hasNext()` and `next()`, it provides backward traversal via `hasPrevious()` and `previous()`, indices on both sides of the cursor, and the modification operations `add()` and `set()`.

The most important point for understanding modification operations is that the cursor does not point at a current element. It lies between two elements, at the position from which the next element will be returned by `next()`.

For the list:

~~~text
Index:        0       1       2
List:       [ A ]   [ B ]   [ C ]
                ^
             cursor = 1
~~~

At this position:

- `next()` returns B and moves the cursor after B.
- `previous()` returns A and moves the cursor before A.
- `nextIndex()` returns 1, the index of the element `next()` will return.
- `previousIndex()` returns 0, the index of the element `previous()` will return.

When the cursor is at the start of the list, `previousIndex()` is -1. When the cursor is at the end of the list, `nextIndex()` equals the list size.

## Contract of the three modification operations

The three methods have different effects and state rules:

| Method | Effect on list | State condition |
|---|---|---|
| `add(E e)` | Inserts element immediately before the element `next()` would return; if no next element exists, inserts at the end. | Can be called at the current cursor position. After calling, `remove()` and `set()` are invalid until the next successful `next()` or `previous()`. |
| `remove()` | Removes the element most recently returned by `next()` or `previous()`. | Can only be called once per successful `next()` or `previous()`; cannot be called before a last-returned element exists or after `add()`. |
| `set(E e)` | Replaces the value of the element most recently returned by `next()` or `previous()`. | Requires a most recent successful `next()` or `previous()` and no intervening `add()` or `remove()` since that call. |

`set()` does not move the cursor and does not change the element count. Multiple consecutive `set()` calls remain valid as long as neither `add()` nor `remove()` has occurred since the most recent cursor movement.

After an `add()` or `remove()` call, the iterator no longer has a valid last-returned element for `set()` or `remove()` to use. You must call `next()` or `previous()` successfully before using these two methods again.

## Why does IllegalStateException occur?

`IllegalStateException` indicates that an operation requires an iterator state that does not currently exist. The error does not necessarily mean the list is wrong; usually client code called a modification method in the wrong sequence.

For example, right after creating an iterator:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.remove();       // IllegalStateException
iterator.set("Lan");     // IllegalStateException
~~~

No `next()` or `previous()` has succeeded yet, so no element has been selected to remove or replace.

Conversely, `add()` does not require a last-returned element. It inserts at the cursor position:

~~~java
ListIterator<String> iterator = names.listIterator();
iterator.add("Chi");
~~~

After this statement, the list is `["Chi", "An", "Binh"]` and the cursor lies immediately after the inserted element. Calling `remove()` or `set()` right afterward is still invalid because `add()` invalidated any previous modification permission on a prior returned element (if one existed).

## Rule for add(): insert at cursor and advance past the new element

`add(e)` inserts the element at the cursor position. The new element lies before the element `next()` will return after insertion. The cursor advances past the newly added element, so the next `previous()` call can return that new element.

Suppose the initial list is A, B, C and the cursor is between A and B:

~~~text
Before add("X"):

[A] | [B] [C]
     ^
   cursor
~~~

After `add("X")`:

~~~text
[A] [X] | [B] [C]
          ^
        cursor
~~~

Consequences:

- The list increases in size by one element.
- `nextIndex()` increases by one because the new element sits before the next element.
- `previousIndex()` points to the position of the newly inserted element.
- The next `next()` returns B.
- The next `previous()` returns X.
- `remove()` and `set()` are invalid until the next successful `next()` or `previous()`.

Example:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.add("Chi");

System.out.println(names);            // [An, Chi, Binh]
System.out.println(iterator.next());  // Binh
~~~

After `next()` returns An, the cursor lies between An and Binh. `add("Chi")` inserts Chi at that position and moves the cursor between Chi and Binh. Thus `next()` returns Binh, not Chi again.

If you want to read back the newly added element, you can call `previous()` right after `add()`:

~~~java
iterator.add("Dung");
System.out.println(iterator.previous()); // Dung
~~~

This `previous()` call establishes a new last-returned element. Therefore `set()` or `remove()` can be called after it according to their respective rules.

You can call `add()` multiple times consecutively. Each call inserts at the cursor and advances the cursor past the new element; there is no need to call `next()` or `previous()` between additions.

## Rule for remove(): remove the element just returned

`remove()` removes the element returned by the most recent successful `next()` or `previous()` call. It does not remove the element `next()` is about to return, nor does it necessarily remove the element at the start of the list.

### After next(), remove() deletes the element before the cursor

Suppose the list is A, B, C and the cursor is at the start:

~~~text
[A] [B] [C]
 ^
cursor
~~~

Calling `next()` returns A and moves the cursor between A and B. Calling `remove()` removes A:

~~~text
Before remove():
[A] | [B] [C]

After remove():
| [B] [C]
^
cursor
~~~

The cursor moves back one index position because the element before it was removed. The next `next()` call returns B.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.remove();

System.out.println(names);           // [Binh, Chi]
System.out.println(iterator.next()); // Binh
~~~

### After previous(), remove() deletes the element after the cursor

If the cursor is at the end of the list A, B, C, `previous()` returns C and moves the cursor between B and C. Calling `remove()` deletes C:

~~~text
Before previous():
[A] [B] [C] |
             ^
           cursor

After previous() returns C:
[A] [B] | [C]

After remove():
[A] [B] |
         ^
       cursor
~~~

In this case, the cursor does not need to move back further because the removed element lay after it. The next `previous()` call returns B.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(names.size());

System.out.println(iterator.previous()); // Chi
iterator.remove();

System.out.println(names);                // [An, Binh]
System.out.println(iterator.previous()); // Binh
~~~

### remove() may only be called once per movement

After `next()` or `previous()` returns an element, `remove()` can be called once. After removal, that removal right is consumed. Calling `remove()` again without moving the iterator throws `IllegalStateException`.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.remove(); // Valid
iterator.remove(); // IllegalStateException
~~~

To remove the next element, you must successfully call `next()` or `previous()` to identify the new element to remove.

## Rule for set(): replace the element just returned

`set(e)` replaces the value of the element returned by the most recent successful `next()` or `previous()` call. It neither adds nor removes an element, so the list size does not change and the cursor position does not change.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");

System.out.println(names);            // [Anh, Binh, Chi]
System.out.println(iterator.next()); // Binh
~~~

After `next()` returns An, the cursor lies between An and Binh. `set("Anh")` replaces An with Anh at that exact position. The next `next()` call still returns Binh.

### set() can be called multiple times consecutively

Unlike `remove()`, `set()` does not consume the right to modify the element just returned. Therefore, multiple consecutive `set()` calls remain valid:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();        // An
iterator.set("Anh");
iterator.set("Anh Nguyen");

System.out.println(names); // [Anh Nguyen, Binh]
~~~

The element being replaced remains the one returned by the most recent `next()` call. `set()` does not move the cursor and does not change which element is recorded as last-returned.

### set() is invalid after add() or remove()

After `add()` or `remove()`, the iterator no longer has a valid last-returned element to replace. Calling `set()` before a new `next()` or `previous()` throws `IllegalStateException`.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.add("Chi");
iterator.set("Dung"); // IllegalStateException
~~~

If you need to replace the newly inserted element, move backward to retrieve it with `previous()` and then call `set()`:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.add("Chi");
iterator.previous();   // Chi
iterator.set("Chau");  // Valid

System.out.println(names); // [Chau, An, Binh]
~~~

## State table: which operation can be called next?

The following table summarizes the valid states after operations. Assume the iterator supports all three modification operations:

| Operation just performed | Call add() next | Call remove() next | Call set() next |
|---|---|---|---|
| Newly created iterator | Valid | IllegalStateException | IllegalStateException |
| Successful next() | Valid | Valid once | Valid |
| Successful previous() | Valid | Valid once | Valid |
| Successful set() | Valid | Valid once | Valid |
| Successful add() | Valid | IllegalStateException | IllegalStateException |
| Successful remove() | Valid | IllegalStateException | IllegalStateException |

Several points to note:

- `add()` can be called at any cursor position, including before the first traversal step or after reaching the end of the list.
- `remove()` and `set()` depend on the element just returned by `next()` or `previous()`.
- `set()` does not clear the last-returned element state, so it can be called repeatedly and `remove()` can still be called afterward.
- `add()` and `remove()` clear the last-returned element state; the iterator must be moved successfully before the next `set()` or `remove()`.
- If `next()` or `previous()` throws `NoSuchElementException`, no new element was returned. Do not treat a failed call as a successful movement that grants `remove()` or `set()` permission.

## Tracing a complete sequence of operations

Starting with the list:

~~~text
[A] [B] [C]
 ^
cursor = 0
~~~

We perform the following operations:

| Step | Statement | List after statement | cursor (nextIndex) | Modifiable element |
|---|---|---|---:|---|
| 0 | Create iterator at start | A, B, C | 0 | None |
| 1 | next() returns A | A, B, C | 1 | A |
| 2 | set(X) | X, B, C | 1 | A (now has value X) |
| 3 | add(Y) | X, Y, B, C | 2 | None |
| 4 | next() returns B | X, Y, B, C | 3 | B |
| 5 | remove() | X, Y, C | 2 | None |
| 6 | previous() returns Y | X, Y, C | 1 | Y |
| 7 | set(Z) | X, Z, C | 1 | Y (now has value Z) |

Corresponding Java code:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

iterator.next();       // A, cursor = 1
iterator.set("X");     // [X, B, C]
iterator.add("Y");     // [X, Y, B, C], cursor = 2

iterator.next();       // B, cursor = 3
iterator.remove();     // [X, Y, C], cursor = 2

iterator.previous();   // Y, cursor = 1
iterator.set("Z");     // [X, Z, C]

System.out.println(values); // [X, Z, C]
~~~

This sequence illustrates three principles: `set()` preserves modification permission on the element just returned; `add()` places the cursor after the new element and disables `set/remove`; `remove()` deletes the exact element just returned and also disables modification permission until the next movement.

## Using ListIterator to modify a list during traversal

A common use case is removing invalid elements. If you use an enhanced for loop and call `list.remove(value)` directly, the list's iterator may detect an external structural modification and throw `ConcurrentModificationException`. Use `ListIterator.remove()` so the iterator updates its own state.

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "An", "Chi")
);

ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("An")) {
        iterator.remove();
    }
}

System.out.println(names); // [Binh, Chi]
~~~

To normalize values in place, use `set()`:

~~~java
List<String> names = new ArrayList<>(
    List.of("  An  ", " Binh", "Chi  ")
);

ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    iterator.set(name.trim());
}

System.out.println(names); // [An, Binh, Chi]
~~~

To insert an element before the first element matching a condition:

~~~java
List<Integer> scores = new ArrayList<>(
    List.of(45, 60, 75)
);

ListIterator<Integer> iterator = scores.listIterator();

while (iterator.hasNext()) {
    int score = iterator.next();

    if (score >= 70) {
        iterator.previous(); // Move cursor back before element 75
        iterator.add(100);
        break;
    }
}

System.out.println(scores); // [45, 60, 100, 75]
~~~

In this example, after `next()` returns 75, the cursor sits after 75. Calling `previous()` returns 75 and moves the cursor before that element. Thus `add(100)` inserts 100 before 75. If you omitted the `previous()` call, the new element would be inserted after 75 because the cursor was positioned behind it.

## Modification methods are optional per implementation

`ListIterator<E>` defines `add()`, `remove()`, and `set()`, which does not mean every list supports every operation. These are optional operations; if unsupported, the implementation throws `UnsupportedOperationException`.

For example:

- `ArrayList` and `LinkedList` support adding, removing, and replacing via `ListIterator`.
- A list created with `Arrays.asList(...)` has a fixed size. `set()` is supported, whereas `add()` and `remove()` are unsupported.
- A list from `List.of(...)` is unmodifiable; modification operations via the iterator are all unsupported.
- `Collections.unmodifiableList(list)` provides a read-only view; the view's iterator forbids modification.

~~~java
List<String> fixed = Arrays.asList("A", "B");
ListIterator<String> iterator = fixed.listIterator();

iterator.next();
iterator.set("X"); // Valid

iterator.add("C"); // UnsupportedOperationException
~~~

Distinguish the two exceptions:

| Exception | Meaning |
|---|---|
| `IllegalStateException` | The operation is invalid for the iterator's current state, e.g., no last-returned element exists yet. |
| `UnsupportedOperationException` | The implementation does not support that type of modification operation, even when the iterator state is valid. |

A call may fail due to state or due to implementation capability. For example, calling `remove()` before `next()` on an iterator that does not support removal may result in `UnsupportedOperationException` depending on the implementation; client code should not depend on the internal check ordering of an iterator that does not support that operation.

## Modifying the list outside ListIterator

For implementations such as `ArrayList` and `LinkedList`, iterators typically have a fail-fast mechanism. If client code directly modifies the list structure while an iterator is active, the next iterator call may throw `ConcurrentModificationException`.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

names.add("Chi"); // Structural modification outside iterator

iterator.next(); // May throw ConcurrentModificationException
~~~

When using `iterator.add()` or `iterator.remove()`, the iterator itself updates its state and the modification count it tracks. Other iterators on the same list may fail-fast after that change.

`set()` replaces an element's value without changing the list's size or structure. For standard implementations like `ArrayList`, this is not a structural modification and does not increment the structural modification count.

Fail-fast is only a best-effort detection mechanism, not a multithreaded synchronization guarantee. If multiple threads need to read and modify a list, you must use synchronization or an appropriate data structure. Do not rely on `ConcurrentModificationException` for thread coordination.

## Testing the add(), remove(), and set() contract

Tests need to verify list contents, cursor positions, and state-based exceptions. JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

import org.junit.jupiter.api.Test;

class ListIteratorMutationTest {

    @Test
    void addInsertsBeforeNextAndMovesCursorPastInsertedElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(Arrays.asList("A", "X", "B", "C"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterNextDeletesTheReturnedElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousDeletesTheReturnedElement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }

    @Test
    void setCanBeRepeatedAfterOneSuccessfulNext() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.set("X");
        iterator.set("Y");

        assertEquals(Arrays.asList("Y", "B"), values);
    }

    @Test
    void addInvalidatesRemoveAndSetUntilNextMovement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.add("X");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class,
            () -> iterator.set("Y"));

        assertEquals("B", iterator.next());
        iterator.set("Y");

        assertEquals(Arrays.asList("A", "X", "Y"), values);
    }

    @Test
    void removeCanOnlyBeCalledOncePerSuccessfulMovement() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B")
        );
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void setIsIllegalBeforeAnySuccessfulMovement() {
        List<String> values = new ArrayList<>(Arrays.asList("A"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class,
            () -> iterator.set("X"));
    }

    @Test
    void fixedSizeListSupportsSetButNotAddOrRemove() {
        List<String> values = Arrays.asList("A", "B");
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.set("X");
        assertEquals(Arrays.asList("X", "B"), values);

        assertThrows(UnsupportedOperationException.class,
            () -> iterator.add("C"));
    }
}
~~~

The tests verify:

1. `add()` inserts before the next element and moves the cursor past the new element.
2. `remove()` removes the just-returned element after both `next()` and `previous()`.
3. `set()` can be called repeatedly after one successful movement.
4. `add()` makes `remove()` and `set()` invalid until the next movement.
5. `remove()` can only be called once per successful movement.
6. `set()` before the first movement throws `IllegalStateException`.
7. A fixed-size list can support `set()` while rejecting `add()`.

## Workflow for choosing the right operation

When modifying a list during traversal, ask yourself:

1. Which elements does the cursor currently stand between?
2. Is the element to modify the one just returned by `next()` or `previous()`?
3. Do you want to replace the value, remove the just-returned element, or insert at the cursor position?
4. Since the most recent `add()` or `remove()`, has there been a new successful `next()` or `previous()`?
5. Does the list implementation support the modification operation being called?
6. Is any other code modifying the list structure directly while the iterator is active?

Use `set()` to replace the value of the just-returned element, `remove()` to delete the just-returned element, and `add()` to insert at the cursor. Once you understand which state each operation consumes or preserves, you can combine all three methods without calling them out of order or throwing off traversal.
