# IllegalStateException When remove() Is Called in an Invalid State

In Java, **Iterator<E>.remove()** is an optional operation used to delete from the collection the element that the Iterator just returned via **next()**. When an Iterator supports removal, it only allows calling **remove()** once after each **next()** call. If **next()** has not been called yet, or the retrieved element has already been removed and **remove()** is called again, the Iterator must throw **IllegalStateException**.

This exception reflects the **state of the traversal**: the current removal request is not tied to a valid recently returned element. Understanding this rule prevents bugs when implementing custom Iterators, and helps distinguish state errors from cases where an Iterator does not support removal at all.

## The Contract of Iterator.remove()

A sequential Iterator is commonly used via two operations:

- **hasNext()** reports whether there is a next element. This call does not retrieve an element and does not change the permission to remove the previously retrieved element.
- **next()** returns the next element and updates the Iterator's state. After this successful call, an Iterator that supports removal allows calling **remove()** to delete that exact returned element.

By the **java.util.Iterator** contract, **remove()** deletes the last element returned by the Iterator. This is an optional operation and can only be called once per **next()** call. Two key conditions are:

1. There must have been at least one successful **next()** call since the Iterator was created or since the most recent **remove()** call.
2. The element returned by the most recent **next()** call has not yet been removed by **remove()**.

If an Iterator supports removal but either condition above is unmet, calling **remove()** throws **IllegalStateException**. After successful removal, the Iterator must transition to a state that disallows removing that element again. A subsequent successful **next()** call establishes a new removal permission for the newly received element.

## State Machine for Removal Permission

The rule can be understood with two states:

| Current state | Operation | Result and next state |
| --- | --- | --- |
| No valid recently returned element | **remove()** | Throws **IllegalStateException**; still no element to remove. |
| No valid recently returned element | Successful **next()** | Returns element; transitions to state where **remove()** is allowed. |
| **remove()** allowed | **hasNext()** | Only checks if elements remain; still allowed to remove the just-received element. |
| **remove()** allowed | Successful **next()** | Returns new element; removal permission attaches to the newest element. |
| **remove()** allowed | Successful **remove()** | Deletes the just-received element; transitions back to **remove()** disallowed state. |
| **remove()** disallowed after deletion | Calling **remove()** again | Throws **IllegalStateException**. |

State transition diagram:

~~~mermaid
stateDiagram-v2
    [*] --> CannotRemove
    CannotRemove --> CanRemove: successful next()
    CanRemove --> CanRemove: successful next() / updates target element
    CanRemove --> CannotRemove: successful remove()
    CannotRemove --> CannotRemove: remove() / IllegalStateException
    CannotRemove --> CannotRemove: hasNext()
    CanRemove --> CanRemove: hasNext()
~~~

An easily misunderstood point is that **hasNext()** does not revoke removal permission. For example, after calling **next()**, the Client can call **hasNext()** and then **remove()**; the removal still targets the element just returned by **next()**. Conversely, if **next()** is called one more time before removing, the target element shifts to the newest element.

## Valid and Invalid Operation Sequences

Suppose an Iterator supports **remove()** and is traversing elements **A**, **B**, **C**:

| Call sequence | Valid? | Explanation |
| --- | --- | --- |
| **remove()** immediately after creating Iterator | No | No successful **next()** call has occurred yet. |
| **next(); remove()** | Yes | Removes the element just returned by **next()**. |
| **next(); hasNext(); remove()** | Yes | **hasNext()** does not alter the target element. |
| **next(); remove(); remove()** | No on the second **remove()** | The received element was already removed; no new **next()** yet. |
| **next(); next(); remove()** | Yes | Removes the element returned by the second **next()**; the first element is not removed. |
| **next(); remove(); next(); remove()** | Yes | Each successful **next()** opens a new removal permission. |

Example with a list's Iterator:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

iterator.next();       // "An"
iterator.hasNext();    // true, does not revoke remove() permission
iterator.remove();     // removes "An"

iterator.next();       // "Binh"
iterator.remove();     // removes "Binh"

// iterator.remove();  // IllegalStateException: next() not called again
System.out.println(names); // [Chi]
~~~

In the example, **remove()** modifies the collection through the Iterator itself. This is the contract-compliant safe way to delete elements during traversal. If the Client calls **names.remove(...)** directly while an **ArrayList** Iterator is active, the Iterator may detect an out-of-band structural modification and throw **ConcurrentModificationException** on a subsequent traversal operation.

## Distinguishing IllegalStateException from Other Exceptions

Not every error when calling **remove()** is **IllegalStateException**. You must identify exactly which contract was violated:

| Exception | Cause | Example |
| --- | --- | --- |
| **IllegalStateException** | The Iterator supports removal, but the current state does not allow it: **next()** has not been called yet, or **remove()** was already called after the latest **next()**. | **next(); remove(); remove()**. |
| **UnsupportedOperationException** | The Iterator does not support the remove operation. This is an optional operation in the **Iterator** interface. | Calling **remove()** on an Iterator obtained from an unmodifiable collection. |
| **NoSuchElementException** | Client calls **next()** when no elements remain. | Traversing past the end of the collection and continuing to call **next()**. |
| **ConcurrentModificationException** | A fail-fast Iterator detects that the collection was structurally modified outside operations permitted by the Iterator. | Calling **list.add(...)** while an **ArrayList** Iterator is in use. |

**IllegalStateException** and **UnsupportedOperationException** address two distinct issues. The first says **the timing of the call is invalid** for the Iterator's state. The second says **this Iterator type does not provide the removal operation**. If an Iterator does not support removal, the Client must expect **UnsupportedOperationException**; you should not rely on state checks beforehand to guess that the call will throw **IllegalStateException**.

By default, the **remove()** method in the **Iterator** interface throws **UnsupportedOperationException**. An implementation class only needs to override this method when it intends to provide deletion capability. Therefore, before designing a Client that depends on **remove()**, check the contract of the specific collection or Iterator the Client receives.

## Implementing remove() with Correct State

When implementing a custom Iterator that supports removal, you must save the position of the most recently returned element. A sentinel value such as **-1** can indicate that no element is currently eligible for removal. After successful removal, reset the sentinel to prevent a subsequent call from deleting twice.

The example below illustrates a simple collection backed by an **ArrayList**. The Iterator manages traversal position, the position of the last returned element, and external structural modification detection. **remove()** updates both the collection and the cursor so the next element is not skipped.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class RemovableSequence<E> implements Iterable<E> {
    private final ArrayList<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private int cursor;
            private int lastReturned = -1;
            private int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < elements.size();
            }

            @Override
            public E next() {
                checkForComodification();
                if (cursor >= elements.size()) {
                    throw new NoSuchElementException();
                }
                lastReturned = cursor;
                return elements.get(cursor++);
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned < 0) {
                    throw new IllegalStateException(
                        "Call next() once before remove()");
                }

                elements.remove(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;

                modCount++;
                expectedModCount = modCount;
            }
        };
    }

    @Override
    public String toString() {
        return elements.toString();
    }
}
~~~

Three details in the implementation determine correctness:

1. **Marking a valid element:** **next()** assigns **lastReturned** to the index of the just-returned element. When a new Iterator is created, the value is **-1**, so **remove()** before **next()** fails.
2. **Checking and removing once:** **remove()** checks **lastReturned**. If invalid, it throws **IllegalStateException**. If valid, it deletes the element and sets **lastReturned** to **-1**, preventing a second deletion.
3. **Adjusting the cursor:** When an element is deleted from the **ArrayList**, subsequent elements shift left by one position. Setting **cursor = lastReturned** ensures the next **next()** call reads the element that just shifted into that slot without skipping an element.

**modCount** and **expectedModCount** in the example merely illustrate a fail-fast policy for structural modifications outside the Iterator. After the Iterator deletes an element itself, it updates both values so traversal continues normally. This detection mechanism is not thread synchronization and does not guarantee safety under concurrent multi-threaded access.

## Verifying Behavior by Example

The following program tests two invalid states and one valid removal sequence:

~~~java
public final class IteratorRemoveDemo {
    private static void expectIllegalState(
            String description, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError(
                "Expected IllegalStateException: " + description);
        } catch (IllegalStateException expected) {
            System.out.println(description + ": "
                + expected.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        RemovableSequence<String> sequence =
            new RemovableSequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");

        Iterator<String> iterator = sequence.iterator();

        expectIllegalState(
            "remove before next", iterator::remove);

        System.out.println(iterator.next()); // A
        iterator.hasNext();                  // does not alter remove permission
        iterator.remove();                   // removes A

        System.out.println(iterator.next()); // B
        iterator.remove();                   // removes B

        expectIllegalState(
            "remove twice", iterator::remove);

        System.out.println(iterator.next()); // C
        System.out.println(sequence);        // [C]
    }
}
~~~

Expected output:

~~~text
remove before next: IllegalStateException
A
B
remove twice: IllegalStateException
C
[C]
~~~

If the **next()** call between two **remove()** calls is omitted, the Iterator has no new element to delete and must reject the second removal. Calling **next()** to receive **C** grants removal permission again for element **C**.

## Notes When Using Iterator in a Client

When a Client needs to delete elements during traversal, keep the Iterator reference and call **iterator.remove()** after receiving the element to delete. A for-each loop does not expose an Iterator variable to the Client, so **remove()** cannot be called directly on the hidden Iterator inside the loop.

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        iterator.remove();
    }
}
~~~

Do not call **remove()** before **next()**, do not call it repeatedly after deleting the current element, and do not modify the collection directly while the Iterator is traversing if the collection's contract forbids it. With **ListIterator<E>**, the same rule applies to the last element returned by **next()** or **previous()**; additionally, calling **add()** also affects the state allowing **remove()** and **set()**.

When testing a custom Iterator, at a minimum verify that: **remove()** before **next()** throws **IllegalStateException**; **next()** followed by **remove()** deletes the exact element; calling **remove()** twice consecutively is rejected; the subsequent **next()** still returns the exact next element; and an Iterator that does not support removal throws **UnsupportedOperationException**. These checks confirm the state contract and ensure consistent Iterator usage by Clients.
