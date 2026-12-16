# add(): Inserting at the Cursor and Cursor Position After Insertion

## Lesson Objectives

**ListIterator<E>** extends list traversal capabilities by supporting forward movement, backward movement, and element updates. The **add(E element)** method inserts a new element at the current cursor position. To use this method properly, you must understand that the cursor lies between two elements, the new element is placed before the element **next()** will return, and the cursor advances past the newly inserted element.

The Iterator pattern lets client code traverse elements sequentially without knowing the internal storage structure. In Java, **ListIterator<E>** adds the ability to edit a list directly at the traversal position. The **add()** method is particularly useful when building result lists, inserting elements before the next element, or updating a list according to a traversal rule.

After this lesson, you can:

- Describe the cursor position of ListIterator before and after calling **add()**.
- Determine which element a new element is inserted before.
- Predict the results of subsequent **next()**, **previous()**, **nextIndex()**, and **previousIndex()** calls after insertion.
- Distinguish **add()** from **set()** and **List.add(index, element)**.
- Recognize the limitations of add and the exceptions that can occur.
- Write tests for inserting at the start, middle, end, and inserting multiple consecutive elements.

Examples use Java 11 or later. The testing section uses JUnit 5.

## 1. ListIterator places the cursor between elements

Unlike thinking of a cursor pointing directly at an element, **ListIterator** has a position located between two elements. For the list:

~~~text
[A] [B] [C]
~~~

There are four valid cursor positions:

~~~text
 0       1       2       3
 |  A  |  B  |  C  |
~~~

A list with n elements has n + 1 cursor positions. Position 0 lies before the first element; position n lies after the last element.

Two index methods help observe this position:

- **nextIndex()** returns the index of the element that the next call to **next()** will return. If no next element remains, it returns the list size.
- **previousIndex()** returns the index of the element that the next call to **previous()** will return. If no previous element remains, it returns -1.

Example:

~~~java
List<String> names = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = names.listIterator(1);

System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
~~~

The cursor is at position 1, between A and B. Therefore, **next()** will return B and **previous()** will return A.

The **listIterator(index)** method allows creating an iterator starting at a specified position. The index must be in the range 0 to **size()**, inclusive; otherwise, the method throws **IndexOutOfBoundsException**.

## 2. add() inserts before the next element

The contract of **ListIterator.add(E element)** specifies that the new element is inserted immediately before the element that **next()** would return, if any, and after the element that **previous()** would return, if any.

Picture the cursor as an insertion slot. When calling **add()**, the element is placed into that slot. After insertion, the cursor lies immediately after the new element.

With an initial list:

~~~text
[A] | [B] [C]
     ^
   cursor
~~~

Calling:

~~~java
iterator.add("X");
~~~

Result:

~~~text
[A] [X] | [B] [C]
          ^
        cursor
~~~

The list becomes [A, X, B, C]. The cursor has advanced past X, so:

- The next **next()** returns B, the element that originally lay after the insertion position.
- The next **previous()** returns X, the element just inserted.
- **nextIndex()** is 2.
- **previousIndex()** is 1.

This is the core rule to remember: **add() inserts at the cursor and then places the cursor after the newly inserted element**.

## 3. Step-by-step example with next(), add(), and previous()

Consider the list [A, B, C] and an iterator starting at position 0:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

System.out.println(iterator.next()); // A
iterator.add("X");

System.out.println(values);              // [A, X, B, C]
System.out.println(iterator.next());     // B
System.out.println(iterator.previous()); // B
~~~

Progression:

1. Initially the cursor is before A.
2. **next()** returns A and moves the cursor between A and B.
3. **add("X")** inserts X between A and B, and moves the cursor between X and B.
4. **next()** returns B because B is the next element after the cursor.
5. **previous()** returns B because immediately before the cursor at that moment is B.

If you want to inspect the newly inserted element directly with **previous()**, call it right after add:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");

System.out.println(iterator.previous()); // X
System.out.println(iterator.next());     // X
System.out.println(iterator.next());     // B
~~~

Immediately after insertion, the cursor lies after X. Calling **previous()** returns X and moves the cursor before X; calling **next()** afterward returns X again.

## 4. Inserting at the start, middle, and end of the list

The insertion position is determined by the cursor at the time **add()** is called, not by the index of the last returned element.

| Cursor position before add() | Initial list | List after add("X") | nextIndex() after insertion |
|---|---|---|---:|
| Start of list | [A, B] | [X, A, B] | 1 |
| Between A and B | [A, B] | [A, X, B] | 2 |
| End of list | [A, B] | [A, B, X] | 3 |

### Inserting at the start

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.add("X");

System.out.println(values);                   // [X, A, B]
System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.previous());      // X
~~~

The iterator starts at position 0. Element X is inserted before A. After insertion, the cursor is at position 1, immediately after X.

### Inserting in the middle

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");

System.out.println(values);                   // [A, X, B, C]
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.previous());      // X
~~~

The cursor is initially between A and B. X is inserted there. After insertion, the cursor lies between X and B.

### Inserting at the end

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator(values.size());

iterator.add("X");

System.out.println(values);                   // [A, B, X]
System.out.println(iterator.nextIndex());     // 3
System.out.println(iterator.previousIndex()); // 2
System.out.println(iterator.hasNext());       // false
System.out.println(iterator.previous());      // X
~~~

When the cursor is at the end of the list, **next()** has no elements left to return. Calling **add("X")** appends X to the end; the cursor sits after X. Therefore, **hasNext()** returns false and **previous()** returns X.

## 5. Inserting multiple consecutive elements

After each **add()** call, the cursor sits after the newly inserted element. Thus, consecutive insertions preserve the call order.

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");
iterator.add("Y");

System.out.println(values);                   // [A, X, Y, B]
System.out.println(iterator.nextIndex());     // 3
System.out.println(iterator.previousIndex()); // 2
System.out.println(iterator.next());          // B
System.out.println(iterator.previous());      // B
System.out.println(iterator.previous());      // Y
~~~

After inserting X, the cursor stands after X and before B. The subsequent insertion of Y happens at that exact cursor, so Y is placed after X and before B. The cursor then stands after Y.

The result is [A, X, Y, B], not [A, Y, X, B]. If you need to insert multiple elements in reverse order, reverse the input order or adjust your traversal strategy deliberately.

## 6. Distinguishing add() from set() and List.add(index, element)

All three operations can change the list contents, but their meanings differ:

| Operation | Effect | Increases size? | Effect on ListIterator cursor |
|---|---|---:|---|
| **ListIterator.add(e)** | Inserts element at cursor position | Yes | Cursor advances past the new element |
| **ListIterator.set(e)** | Replaces element most recently returned by next()/previous() | No | Does not change cursor position |
| **List.add(index, e)** | Inserts at the passed index | Yes | Existing iterators may be invalidated per the list's modification rules |

Example replacing an element:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

iterator.next();      // A
iterator.set("X");    // Replaces A with X

System.out.println(values); // [X, B, C]
~~~

Example inserting by index:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));

values.add(1, "X");

System.out.println(values); // [A, X, B, C]
~~~

Calling **List.add(index, e)** does not manage the state of a specific iterator. If another iterator exists on the same list, modifying structure outside that iterator can cause a fail-fast iterator to detect the change and throw **ConcurrentModificationException**.

When you are traversing and want to insert relative to the current position, use **ListIterator.add()**. When you already know a specific index and do not need to drive a traversal, **List.add(index, e)** may express intent more clearly.

## 7. State of remove() and set() after add()

**ListIterator** has state rules for update operations. After calling **add()**, there is no element most recently returned by **next()** or **previous()** for **remove()** or **set()** to act upon. Hence, calling either method immediately throws **IllegalStateException**.

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.next();  // A
iterator.add("X");

// Both operations below are invalid immediately after add():
// iterator.remove();
// iterator.set("Y");
~~~

To continue using **remove()** or **set()**, call **next()** or **previous()** to re-establish a last-returned element.

Example:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.next();       // A
iterator.add("X");     // [A, X, B], cursor after X
String inserted = iterator.previous(); // X
iterator.set("Y");     // Replaces X with Y

System.out.println(values); // [A, Y, B]
~~~

After **previous()**, X becomes the most recently returned element. Therefore, **set("Y")** is valid and replaces X with Y without changing the list size.

## 8. Limitations and exceptions of add()

**ListIterator.add()** is an optional operation. Not every list allows element insertion.

For example, lists created with **List.of()** are immutable:

~~~java
List<String> values = List.of("A", "B");
ListIterator<String> iterator = values.listIterator();

iterator.add("X"); // Throws UnsupportedOperationException
~~~

If you need insertion, use a modifiable list such as **ArrayList**:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B"));
ListIterator<String> iterator = values.listIterator();

iterator.add("X");

System.out.println(values); // [X, A, B]
~~~

Possible exceptions:

| Exception | Case |
|---|---|
| **UnsupportedOperationException** | The iterator or list does not support insertion |
| **ClassCastException** | The element's type is incompatible with the list's type constraints, often possible when using raw types |
| **NullPointerException** | The list does not allow null and the inserted element is null |
| **IllegalArgumentException** | A property of the element causes the list to reject adding it |
| **ConcurrentModificationException** | The iterator detects external structural modification under the fail-fast mechanism |

Not every implementation throws every exception in the table. Behavior depends on the contract and policy of the specific list.

### Note on ArrayList and unmodifiable lists

**ArrayList** supports insertion via **ListIterator.add()**. By contrast, **List.of()** does not support size changes. A list wrapped by **Collections.unmodifiableList()** also rejects insertion through its iterator.

Additionally, **Arrays.asList()** returns a fixed-size list: you can use **set()** to replace elements, but you cannot insert or remove elements. Therefore, distinguish "can update values" from "can change size".

## 9. Inserting while traversing and modifying the collection externally

When the iterator itself inserts via **add()**, the iterator can update its internal state to continue traversal. This is part of the supported operation contract.

Conversely, if other code calls **list.add()**, **list.remove()**, or another operation that structurally modifies the list while an iterator is active, the iterator may detect the change and throw **ConcurrentModificationException**.

Example of what not to do:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

while (iterator.hasNext()) {
    String value = iterator.next();

    if (value.equals("B")) {
        values.add("X"); // Modification outside the iterator
    }
}
~~~

If the goal is to insert X after encountering B, use the iterator itself:

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

while (iterator.hasNext()) {
    String value = iterator.next();

    if (value.equals("B")) {
        iterator.add("X");
    }
}

System.out.println(values); // [A, B, X, C]
~~~

After **next()** returns B, the cursor lies between B and C. **add("X")** inserts X at that position, after B and before C. The iterator continues traversing from C; X is not returned by the next **next()** call because the cursor already sits after X.

Fail-fast is only a best-effort detection mechanism, not a synchronization lock. **ListIterator** does not make a list safe when multiple threads modify it concurrently. If concurrent access is needed, you must follow the synchronization policy and contract of the collection in use.

## 10. Testing insertion positions with JUnit 5

Tests should verify both the list contents and the cursor position after insertion. Checking only that the list contains the new element is insufficient, because the behavior of **next()** and **previous()** after insertion is also an essential part of the contract.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorAddTest {

    @Test
    void addAtBeginningMovesCursorAfterInsertedElement() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        iterator.add("X");

        assertEquals(List.of("X", "A", "B"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals(0, iterator.previousIndex());
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("A", iterator.next());
    }

    @Test
    void addInMiddlePlacesElementBeforeNext() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(List.of("A", "X", "B", "C"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals(1, iterator.previousIndex());
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void addAtEndAppendsAndPreviousReturnsInsertedElement() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator(values.size());

        iterator.add("X");

        assertEquals(List.of("A", "B", "X"), values);
        assertFalse(iterator.hasNext());
        assertEquals(3, iterator.nextIndex());
        assertEquals(2, iterator.previousIndex());
        assertEquals("X", iterator.previous());
    }

    @Test
    void consecutiveAddsPreserveCallOrder() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");
        iterator.add("Y");

        assertEquals(List.of("A", "X", "Y", "B"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void addInvalidatesRemoveAndSetUntilNextOrPrevious() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.add("X");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertThrows(IllegalStateException.class,
                () -> iterator.set("Y"));

        assertEquals("X", iterator.previous());
        iterator.set("Y");

        assertEquals(List.of("A", "Y", "B"), values);
    }

    @Test
    void immutableListDoesNotSupportAdd() {
        List<String> values = List.of("A", "B");
        ListIterator<String> iterator = values.listIterator();

        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("X"));
    }
}
~~~

The tests cover:

- Inserting at the start, middle, and end of the list.
- The cursor advancing past the new element.
- **previous()** returning the newly inserted element when called right after add.
- Inserting multiple consecutive elements in the exact call order.
- **remove()** and **set()** being invalid right after add.
- An immutable list rejecting the insertion operation.

If the application uses a List implementation other than **ArrayList**, test against the exact contract that implementation provides. Do not assume internal costs or behavior are identical across all list types.

## 11. Checklist before using ListIterator.add()

1. Which element is the cursor currently positioned before?
2. Will the new element be inserted before the element **next()** would return, or at the end of the list?
3. After insertion, does the cursor lie immediately after the new element?
4. Do **nextIndex()** and **previousIndex()** reflect the new position?
5. Will the next call to **next()** return the element that lay after the insertion position?
6. Will **previous()** right after add return the newly inserted element?
7. Does the list support resizing?
8. Are you calling **remove()** or **set()** right after add without calling next/previous?
9. Is the list structure being modified outside the iterator during traversal?
10. Have you tested insertion at the start, middle, end, and consecutive insertions?

## Self-assessment

1. Where does **ListIterator** place the cursor relative to the elements in a list?
2. When calling **add(e)**, which element is the new element inserted before?
3. After add succeeds, on which side of the newly inserted element does the cursor sit?
4. Immediately after add, what elements do **next()** and **previous()** respectively return?
5. If X and then Y are inserted consecutively on the same iterator, what is the order of the two elements in the list?
6. Why does **add()** differ from **set()**?
7. Why can calling **remove()** or **set()** right after add throw **IllegalStateException**?
8. Why does **List.of(...).listIterator().add(...)** throw **UnsupportedOperationException**?
9. Why is using **ListIterator.add()** more appropriate than calling **list.add()** directly while traversing?

**Answer hints:** The ListIterator cursor lies between elements; a list of n elements has n + 1 cursor positions. **add(e)** inserts immediately before the element next() will return and after the element previous() will return. After insertion, the cursor advances past the new element; previous() immediately afterward returns the newly inserted element, while next() returns the element that stood after the insertion point. Consecutively inserting X then Y produces the order X, Y. **set()** replaces the element just returned by next/previous, whereas add() increases the size. After add, no element has been freshly returned for remove/set to act on, so next/previous must be called first. List.of() does not support resizing. Using ListIterator.add() keeps the insertion coordinated with traversal state, avoiding structural modification outside the iterator.
