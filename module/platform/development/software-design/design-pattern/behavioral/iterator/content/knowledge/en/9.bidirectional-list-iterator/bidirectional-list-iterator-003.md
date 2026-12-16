# The Cursor Lies Between Elements and the Meaning of Position size()

**ListIterator<E>** allows traversing a list in both directions. To understand **next()**, **previous()**, **nextIndex()**, and **previousIndex()** properly, picture the iterator's cursor sitting in a gap between two elements, rather than sitting directly on an element.

For a list with **size()** elements, there are **size() + 1** valid cursor positions: before the first element, between consecutive pairs of elements, and after the last element. Therefore, position **size()** is a valid position at the end of the list. At that position, **hasNext()** returns **false**, whereas **hasPrevious()** still returns **true** if the list is non-empty. This is the basis for traversing a list backward by initializing **ListIterator** at **list.size()**.

## 1. The cursor is a gap between elements

Suppose a list has three elements:

~~~text
Element index:     0       1       2
                 +-----+-------+-------+
List:            | An  | Binh  | Chi   |
                 +-----+-------+-------+
Cursor position:  ^       ^       ^       ^
Cursor index:     0       1       2       3
~~~

The cursor does not point at **An**, **Binh**, or **Chi**. It indicates the gap where the next element will be retrieved by **next()**. The element immediately to the left of the cursor is the one **previous()** will retrieve.

For a list of **n** elements:

- **nextIndex()** returns the index of the element that **next()** will return next; its value lies in the range **0** to **n**.
- **previousIndex()** returns the index of the element that **previous()** will return next; its value lies in the range **-1** to **n - 1**.
- **hasNext()** is equivalent to **nextIndex() < size()**.
- **hasPrevious()** is equivalent to **previousIndex() >= 0**.

These two indices describe the two sides of the same gap. At position **k**, **nextIndex()** equals **k** and **previousIndex()** equals **k - 1**.

## 2. The special meaning of position size()

For the list **["An", "Binh", "Chi"]**, **size()** equals **3**. Cursor position **3** lies after the last element:

~~~text
                 +-----+-------+-------+
List:            | An  | Binh  | Chi   |
                 +-----+-------+-------+
Cursor position:  0       1       2       3^
                                               end of list
~~~

At the end position:

| Expression | Result | Meaning |
|---|---:|---|
| **nextIndex()** | **3** | If **next()** were called, the element to retrieve would have index 3, which is outside the list. |
| **previousIndex()** | **2** | **previous()** will retrieve the last element, at index 2. |
| **hasNext()** | **false** | No elements remain to the right of the cursor. |
| **hasPrevious()** | **true** | An element exists to the left of the cursor. |

Therefore, **list.listIterator(list.size())** is a valid way to start traversing backward from the end of the list:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
ListIterator<String> iterator = names.listIterator(names.size());

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
// Chi
// Binh
// An
~~~

**size()** is the number of elements, and at the same time the index of the cursor position after the last element. It is not the index of the last element. The index of the last element is **size() - 1**, if the list is non-empty.

## 3. Valid position range of ListIterator

The no-argument **listIterator()** method starts at position **0**. The **listIterator(int index)** method lets you choose the starting position, subject to:

\[
0 \le index \le list.size()
\]

Both endpoints are valid:

- **listIterator(0)**: the cursor sits before the first element. You can call **next()** if the list is non-empty, but you cannot call **previous()**.
- **listIterator(list.size())**: the cursor sits after the last element. You can call **previous()** if the list is non-empty, but you cannot call **next()**.

A value less than **0** or greater than **size()** causes **listIterator(index)** to throw **IndexOutOfBoundsException**.

Some common boundary positions:

| List size | Cursor position | nextIndex() | previousIndex() | hasNext() | hasPrevious() |
|---:|---:|---:|---:|---|---|
| 0 | 0 | 0 | -1 | false | false |
| 1 | 0 | 0 | -1 | true | false |
| 1 | 1 | 1 | 0 | false | true |
| 3 | 3 | 3 | 2 | false | true |

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");

ListIterator<String> fromStart = names.listIterator(0);
ListIterator<String> fromMiddle = names.listIterator(1);
ListIterator<String> fromEnd = names.listIterator(names.size());

System.out.println(fromStart.nextIndex());  // 0
System.out.println(fromMiddle.nextIndex()); // 1
System.out.println(fromEnd.nextIndex());    // 3
~~~

Position **1** lies between **An** and **Binh**. Calling **next()** there returns **Binh**; calling **previous()** there returns **An**.

## 4. How do next() and previous() move the cursor?

The two operations move in opposite directions and each returns the element on one side of the cursor:

- **next()** takes the element immediately to the right of the cursor, then moves the cursor past that element to its right.
- **previous()** takes the element immediately to the left of the cursor, then moves the cursor past that element to its left.

~~~mermaid
flowchart LR
    A["Before An"] -->|"next() returns An"| B["Between An and Binh"]
    B -->|"next() returns Binh"| C["Between Binh and Chi"]
    C -->|"next() returns Chi"| D["After Chi"]
    D -->|"previous() returns Chi"| C
    C -->|"previous() returns Binh"| B
    B -->|"previous() returns An"| A
~~~

Example with a three-element list:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.next());          // Binh
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previous());      // Binh
System.out.println(iterator.nextIndex());     // 1
~~~

After **next()** returns **Binh**, the cursor sits after **Binh**. Calling **previous()** immediately afterward returns **Binh** again and moves the cursor back before **Binh**. Similarly, calling **next()** immediately after a successful **previous()** returns the element just retrieved by **previous()**.

If you call **next()** when no next element remains, or **previous()** when no previous element remains, the corresponding method throws **NoSuchElementException**. Check **hasNext()** or **hasPrevious()** before moving if you are unsure of the current position.

## 5. add(), set(), and remove() all depend on the cursor position

**ListIterator** also lets you modify the list at the current traversal position. These operations have specific rules because the iterator must keep the cursor consistent after the list changes.

### 5.1. add() inserts at the current gap

**add(element)** inserts the new element immediately before the element that **next()** would return next, and after the element that **previous()** would return next. After insertion, the cursor moves immediately after the newly added element.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Lan");

System.out.println(names);                    // [An, Lan, Binh, Chi]
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.next());          // Binh
~~~

Before insertion, the cursor is at position **1**, between **An** and **Binh**. After inserting **Lan**, the cursor sits after **Lan** and before **Binh**, so **nextIndex()** equals **2**.

After **add()**, no element is considered the element most recently returned by **next()** or **previous()**. Therefore, you cannot call **set()** or **remove()** immediately after **add()**; a successful **next()** or **previous()** call is required first.

### 5.2. set() replaces the element just retrieved

**set(element)** replaces the element most recently returned by **next()** or **previous()**. This operation does not move the cursor:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");

System.out.println(names);                 // [Anh, Binh, Chi]
System.out.println(iterator.nextIndex()); // 1
~~~

You cannot call **set()** before the iterator returns an element via **next()** or **previous()**. After **add()** or **remove()**, the state allowing **set()** is also cleared until the next valid movement step.

### 5.3. remove() removes the element just retrieved

**remove()** removes the element most recently returned by **next()** or **previous()**. The iterator adjusts the cursor to continue traversal without skipping the next element.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // An
iterator.next();       // Binh
iterator.remove();     // Removes Binh

System.out.println(names);                // [An, Chi]
System.out.println(iterator.nextIndex()); // 1
System.out.println(iterator.next());      // Chi
~~~

After **remove()**, you cannot call **remove()** again without another **next()** or **previous()** call. Calling **remove()** before the first move or calling it repeatedly throws **IllegalStateException**. **set()** also becomes invalid for the removed element.

### 5.4. Modification state summary table

| Operation just performed | Valid element for set/remove? | Cursor position |
|---|---|---|
| Newly created iterator | No | At initialization index |
| Successful **next()** | Yes, element just returned | After element just retrieved |
| Successful **previous()** | Yes, element just returned | Before element just retrieved |
| Successful **add()** | No | After element just inserted |
| Successful **remove()** | No | Adjusted according to removed element |
| Successful **set()** | Still the element just returned | Unchanged |

Not every **ListIterator** implementation supports modification. Calls to **add()**, **set()**, or **remove()** may throw **UnsupportedOperationException** if the list does not allow the respective operation. For example, an iterator from a read-only list may not support modification.

### 5.5. Modifying the list outside the iterator and concurrent traversal

When a **ListIterator** is active, use that iterator itself to add, replace, or remove elements if the list supports those operations. Structurally modifying the list directly via **list.add()** or **list.remove()** while a fail-fast iterator is traversing may cause the next call to throw **ConcurrentModificationException**. Fail-fast is best-effort, not a synchronization guarantee.

**ListIterator** is not inherently thread-safe. Sharing the same stateful iterator across multiple threads without synchronization can corrupt operation order and cursor position. Giving each thread its own iterator also does not solve multiple threads concurrently modifying a list that does not support concurrent access. Use external locking, snapshots, or a concurrent collection matching the semantics your application needs.

For example, **CopyOnWriteArrayList** provides a bidirectional iterator that reads a snapshot at creation time. Traversal does not reflect subsequent modifications; modification operations through the iterator such as **add()**, **set()**, and **remove()** are unsupported. This is a policy of that specific collection, not a general property of every **ListIterator**.

## 6. Example: reverse traversal and editing at the end of the list

Position **size()** is especially useful when you need to read from end to start or process the last element first:

~~~java
List<String> tasks = new ArrayList<>(
        Arrays.asList("Analysis", "Design", "Implementation"));

ListIterator<String> iterator = tasks.listIterator(tasks.size());

while (iterator.hasPrevious()) {
    String task = iterator.previous();
    System.out.println(task);
}
~~~

Output:

~~~text
Implementation
Design
Analysis
~~~

If you need to insert a new element at the end of the list, you can use **listIterator(size())** and then call **add()**:

~~~java
List<String> tasks = new ArrayList<>(Arrays.asList("Analysis", "Design"));
ListIterator<String> end = tasks.listIterator(tasks.size());

end.add("Implementation");

System.out.println(tasks);                  // [Analysis, Design, Implementation]
System.out.println(end.nextIndex());        // 3
System.out.println(end.hasNext());          // false
System.out.println(end.hasPrevious());      // true
~~~

After insertion, the cursor sits after the new element, meaning it remains at the new end position. **hasNext()** is **false** because there is no element to the right, while **hasPrevious()** is **true** because the new element sits immediately to the left.

## 7. Edge cases to test

When implementing or using **ListIterator**, test the following cases:

- Empty list: the only position is **0**, equal to **size()**. Both **hasNext()** and **hasPrevious()** return **false**.
- Cursor at the start (**0**): **previousIndex()** is **-1**; calling **previous()** throws **NoSuchElementException**.
- Cursor at the end (**size()**): **nextIndex()** equals **size()**; calling **next()** throws **NoSuchElementException**.
- Single-element list: from the start, calling **next()** once reaches the end; from the end, calling **previous()** once returns to the start.
- Negative starting index or greater than **size()**: **listIterator(index)** throws **IndexOutOfBoundsException**.
- Calling **remove()** or **set()** without a prior valid **next()**/**previous()**: throws **IllegalStateException**.
- Unmodifiable list: modification operations may throw **UnsupportedOperationException**.

JUnit 5 test example:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ListIteratorPositionTest {
    @Test
    void positionAtSizeIsAfterTheLastElement() {
        List<String> values = Arrays.asList("An", "Binh", "Chi");
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals(3, iterator.nextIndex());
        assertEquals(2, iterator.previousIndex());
        assertFalse(iterator.hasNext());
        assertTrue(iterator.hasPrevious());
        assertEquals("Chi", iterator.previous());
    }

    @Test
    void emptyListHasOneCursorPosition() {
        ListIterator<String> iterator =
                Collections.<String>emptyList().listIterator(0);

        assertEquals(0, iterator.nextIndex());
        assertEquals(-1, iterator.previousIndex());
        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasPrevious());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::previous);
    }

    @Test
    void addInsertsAtCursorAndMovesCursorAfterInsertedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("Lan");

        assertEquals(Arrays.asList("An", "Lan", "Binh"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals("Binh", iterator.next());
    }

    @Test
    void setReplacesLastReturnedElementWithoutMovingCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("An", iterator.next());
        iterator.set("Anh");

        assertEquals(Arrays.asList("Anh", "Binh"), values);
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void removeAfterNextKeepsTheNextElementAvailable() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        iterator.next();
        iterator.remove();

        assertEquals(Arrays.asList("An", "Chi"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals("Chi", iterator.next());
    }

    @Test
    void invalidStartIndexIsRejected() {
        List<String> values = Arrays.asList("An", "Binh");

        assertThrows(IndexOutOfBoundsException.class,
                () -> values.listIterator(-1));
        assertThrows(IndexOutOfBoundsException.class,
                () -> values.listIterator(values.size() + 1));
    }

    @Test
    void setAndRemoveRequireARecentTraversalStep() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("Anh"));

        iterator.add("Lan");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class, () -> iterator.set("Anh"));
    }

    @Test
    void unmodifiableListIteratorRejectsMutations() {
        List<String> values =
                Collections.unmodifiableList(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.set("Anh"));
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("Chi"));
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
~~~

## 8. Rules to remember

1. **ListIterator** places the cursor between elements; it does not place the cursor directly on an element.
2. If the cursor is at position **k**, **nextIndex()** equals **k** and **previousIndex()** equals **k - 1**.
3. The end-of-list position is **size()**, not **size() - 1**.
4. **listIterator(size())** starts at the end: there is no next element, but there may be a previous element.
5. **next()** retrieves the element to the right of the cursor; **previous()** retrieves the element to the left of the cursor.
6. **add()** inserts at the gap and places the cursor after the new element; **set()** and **remove()** act on the element returned by the most recent movement operation.

Understanding the cursor as a gap provides a unified explanation for forward traversal, backward traversal, and list modification. When **size()** is viewed as the valid position after the last element, the indices and behavior of **ListIterator** become consistent at both ends of the list.
