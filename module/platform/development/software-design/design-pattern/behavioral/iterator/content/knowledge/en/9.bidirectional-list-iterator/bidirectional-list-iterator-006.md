# nextIndex() and previousIndex() at the Start, Middle, and End of a List

In Java, **ListIterator<E>** traverses a List in both directions and provides two index methods: **nextIndex()** and **previousIndex()**. These two methods describe the current position of the traversal cursor, helping the Client know at which index the next element will be retrieved or at which index the previous element resides.

The key point is that a ListIterator's cursor lies **between two elements**, not on an element. Therefore, for a list with n elements, the cursor has n + 1 valid positions: before the first element, between elements, and after the last element. At cursor position k, **nextIndex() returns k** and **previousIndex() returns k - 1**. This rule holds true at both the start and the end of the list.

## The cursor lies between elements

Suppose a List contains three elements at indices 0, 1, and 2:

~~~text
Element index:        0        1        2
List:                [A]      [B]      [C]

Cursor position:    ^0       ^1       ^2       ^3
                   start   middle   middle    end
~~~

Cursor positions are numbered from 0 to size. If the cursor is at position k:

- The element that **next()** will return lies at index k, if k is less than size.
- The element that **previous()** will return lies at index k - 1, if k is greater than 0.
- **nextIndex()** returns k, even when the cursor is already at the end of the list.
- **previousIndex()** returns k - 1, even when the cursor is at the start of the list.

Hence, at the start of the list, nextIndex equals 0 and previousIndex equals -1. At the end of a list with n elements, nextIndex equals n and previousIndex equals n - 1. Values -1 or size are not indices of an existing element; they signify that traversal in that direction has no remaining elements.

## Values at the start, middle, and end of the list

For the list [A, B, C], the following table shows the positions:

| Cursor position | nextIndex() | previousIndex() | Element next() can return | Element previous() can return |
| --- | ---: | ---: | --- | --- |
| Before A (start) | 0 | -1 | A | None |
| Between A and B | 1 | 0 | B | A |
| Between B and C | 2 | 1 | C | B |
| After C (end) | 3 | 2 | None | C |

For an empty List, the only cursor lies at position 0. At that position nextIndex returns 0 and previousIndex returns -1. There is no element to retrieve in either direction.

The two index methods do not change the cursor. You can call nextIndex() or previousIndex() multiple times and receive the same result as long as no operation shifts the cursor. Nor do they check whether an element exists in that direction; use hasNext() and hasPrevious() before calling next() or previous().

## How do next() and previous() change indices?

ListIterator starts at the beginning of the list when calling the no-argument **listIterator()**. On each successful next, it returns the element at the cursor position and shifts the cursor right by one position. On each successful previous, it returns the element immediately to the left of the cursor and shifts the cursor left by one position.

With [A, B, C], the following steps illustrate the changes:

| Operation | Element received | Cursor position after operation | nextIndex() | previousIndex() |
| --- | --- | ---: | ---: | ---: |
| Create ListIterator | — | 0 | 0 | -1 |
| next() | A | 1 | 1 | 0 |
| next() | B | 2 | 2 | 1 |
| previous() | B | 1 | 1 | 0 |
| previous() | A | 0 | 0 | -1 |

Notice that after calling next() to receive B, calling previous() immediately afterward returns B again. Similarly, after calling previous() to receive B, calling next() immediately afterward also returns B. The two operations move the cursor across one element in opposite directions.

Movement diagram:

~~~text
Before A      Between A/B    Between B/C     After C
  ^               ^              ^              ^
  0  --next A-->  1  --next B-->  2  --next C--> 3
  0 <--prev A--   1 <--prev B--   2 <--prev C--  3
~~~

If next() is called when hasNext() is false, or previous() is called when hasPrevious() is false, ListIterator throws NoSuchElementException. nextIndex() and previousIndex() still return the valid boundary values as shown in the table above.

## Starting traversal at an arbitrary position

List provides two ways to create a ListIterator:

- **listIterator()** creates the cursor at the start of the list, position 0.
- **listIterator(index)** creates the cursor immediately before the element at index. Index can range from 0 to size, inclusive of size to place the cursor at the end of the list.

Example:

~~~java
List<String> letters = new ArrayList<>(
    Arrays.asList("A", "B", "C", "D"));

ListIterator<String> iterator = letters.listIterator(2);

System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.next());           // C
System.out.println(iterator.previous());       // C
~~~

When index equals 2, the cursor lies between B and C. Thus next() returns C at index 2, while previous() returns B at index 1. After next() returns C, the cursor moves to position 3; calling previous() goes back and returns C.

An index less than 0 or greater than size is not a valid position and causes listIterator(index) to throw IndexOutOfBoundsException. For a four-element list, the valid positions are 0, 1, 2, 3, and 4.

## Checking indices at both ends of the list

The following program prints cursor indices at the start, middle, and end:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

public final class ListIteratorIndexDemo {
    private static void printPosition(
            String label, ListIterator<?> iterator) {
        System.out.println(
            label + ": nextIndex=" + iterator.nextIndex()
            + ", previousIndex=" + iterator.previousIndex());
    }

    public static void main(String[] args) {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C"));

        ListIterator<String> atStart = values.listIterator();
        printPosition("start", atStart);

        atStart.next(); // A
        printPosition("after A", atStart);

        atStart.next(); // B
        printPosition("after B", atStart);

        ListIterator<String> atEnd =
            values.listIterator(values.size());
        printPosition("end", atEnd);

        atEnd.previous(); // C
        printPosition("before C", atEnd);

        ListIterator<String> empty =
            new ArrayList<String>().listIterator();
        printPosition("empty", empty);
    }
}
~~~

Output:

~~~text
start: nextIndex=0, previousIndex=-1
after A: nextIndex=1, previousIndex=0
after B: nextIndex=2, previousIndex=1
end: nextIndex=3, previousIndex=2
before C: nextIndex=2, previousIndex=1
empty: nextIndex=0, previousIndex=-1
~~~

The code creates an Iterator at the end via listIterator(values.size()). At that position no next remains, yet previous is still available. After previous() returns C, the cursor returns to the position immediately before C, so nextIndex is 2 and previousIndex is 1.

## Indices change when adding or removing

ListIterator not only traverses in both directions, it can also add, remove, or replace elements if the List supports those operations. These changes affect indices because the cursor position is defined relative to the current List structure.

**add(E)** inserts the new element immediately before the element next() would return, if any, and after the element previous() would return, if any. After adding, the cursor lies immediately after the new element. Hence both nextIndex and previousIndex increase by one:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");
System.out.println(values);                   // [A, X, B, C]
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.next());           // B
~~~

Before adding, the cursor is at position 1, immediately before B. After inserting X at index 1, the cursor moves to position 2, immediately before B in the new list. Therefore nextIndex is 2 and previousIndex is 1.

**remove()** removes the element most recently returned by next() or previous(). If the most recent retrieval was next(), the cursor moves back one position after removal; both nextIndex and previousIndex decrease by one compared to immediately before remove(). If the most recent retrieval was previous(), the cursor retains its numeric position because the removed element lay immediately before (to the right of) the cursor; the two indices remain unchanged compared to immediately before remove().

Example removing an element just retrieved with next():

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

iterator.next();   // A, cursor = 1
iterator.next();   // B, cursor = 2
iterator.remove(); // Removes B, cursor returns to 1

System.out.println(values);                   // [A, C]
System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.next());           // C
~~~

**set(E)** replaces the element most recently returned by next() or previous(), if ListIterator supports it. Replacement does not change the List size or the cursor position, so nextIndex and previousIndex remain unchanged. set is only valid after next or previous has been called and neither add nor remove has been called since that element retrieval.

## State rules when using add(), set(), and remove()

Modification operations have their own state rules:

| Operation | Condition | Effect on cursor and indices |
| --- | --- | --- |
| **next()** | hasNext() must be true | Cursor advances one position; both indices increase by one. |
| **previous()** | hasPrevious() must be true | Cursor moves back one position; both indices decrease by one. |
| **add(E)** | Can be called at cursor position if List supports it | Inserts before next element; cursor moves after new element; both indices increase by one. |
| **remove() after next()** | Must have element just returned by next(); no remove or add since that retrieval | Removes returned element; cursor moves back one position, both indices decrease by one. |
| **remove() after previous()** | Must have element just returned by previous(); no remove or add since that retrieval | Removes returned element; cursor keeps numeric position, both indices stay unchanged. |
| **set(E)** | Must have element just returned by next() or previous(); no add or remove since that retrieval | Replaces element; cursor position and indices stay unchanged. |

After calling add(), you cannot call set() or remove() until next() or previous() succeeds to identify the target element. After calling remove(), you must also call next() or previous() before calling set or remove again. set() can be called multiple times on the same element just returned, provided no add() or remove() intervenes.

Modification operations are optional. An immutable List or a ListIterator that does not support modification may throw UnsupportedOperationException. Do not assume every ListIterator permits add, set, and remove.

## Distinguishing cursor index from the index of the element just returned

A common mistake is treating nextIndex() as the index of the element just retrieved. In reality:

- After next(), the element just returned is at **previousIndex()**.
- After previous(), the element just returned is at **nextIndex()**.

For example, suppose the cursor starts at position 1 in [A, B, C]. Calling next() returns B and moves the cursor to position 2. Then nextIndex is 2, while previousIndex is 1; the returned element B has index 1. Calling previous() immediately afterward returns B and moves the cursor back to position 1; now nextIndex is 1 and previousIndex is 0.

Therefore, if you need to know the position of the element just retrieved for display or logging, you must account for the direction of the operation just performed. nextIndex and previousIndex describe the two elements that the two directions can return from the current cursor position, not a fixed property of a currently selected element.

## Edge cases to test

| Case | Result to verify |
| --- | --- |
| Empty List | nextIndex is 0, previousIndex is -1; hasNext and hasPrevious are both false. |
| Cursor at start of non-empty List | nextIndex is 0, previousIndex is -1. |
| Cursor in middle | nextIndex is k, previousIndex is k - 1. |
| Cursor at end of List with n elements | nextIndex is n, previousIndex is n - 1. |
| Calling next at end | Throws NoSuchElementException; indices do not change. |
| Calling previous at start | Throws NoSuchElementException; indices do not change. |
| Creating listIterator(size) | Cursor at end; only previous is possible if List is non-empty. |
| Creating listIterator(-1) or listIterator(size + 1) | Throws IndexOutOfBoundsException. |
| Calling add at start or end | Inserts right at cursor position and updates nextIndex/previousIndex. |
| Removing the sole element | List becomes empty; cursor returns to position 0, nextIndex 0 and previousIndex -1. |
| Calling set before next/previous or after add/remove | Throws IllegalStateException. |

## Checklist for reading and controlling ListIterator

- View the cursor as a gap between elements, with positions from 0 to size.
- At position k, nextIndex is k and previousIndex is k - 1.
- Use hasNext() or hasPrevious() before calling next() or previous().
- Use listIterator(index) to start at a specific position, in the range from 0 to size.
- After next(), the element just returned has index previousIndex().
- After previous(), the element just returned has index nextIndex().
- After add(), the cursor lies after the new element; after remove(), check the element-retrieval direction to understand the cursor adjustment.
- Only use add(), set(), and remove() when the specific ListIterator supports those operations.

Understanding nextIndex() and previousIndex() in terms of cursor position enables the Client to traverse in both directions without confusing element indices with iteration state. It also provides the foundation for inserting, removing, and replacing elements at the exact right position when using ListIterator in Java.
