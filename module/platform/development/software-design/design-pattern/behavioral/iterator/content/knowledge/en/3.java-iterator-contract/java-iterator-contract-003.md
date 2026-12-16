# next(): Returning the Next Element and Updating Traversal State

## Objectives

After this lesson, you will be able to:

- Interpret the exact contract of the **Iterator<E>.next()** method in Java.
- Track the position of the next element and the most recently returned element in an iterator.
- Implement **next()** so that each successful call returns one element and updates state once.
- Handle exhausted state, **null** elements, the **remove()** operation, and collection modifications during traversal.
- Write tests for key state transitions of an iterator.

## The Contract of next()

In Java, **Iterator<E>** is the general interface for traversing a sequence of elements of type **E**. The **next()** method has return type **E** and performs two tightly coupled actions:

1. Returns the next element in the iteration order.
2. Advances the iterator state so the subsequent retrieval points to the element after the one just returned.

One successful call corresponds to consuming one element. If the iterator has no remaining elements, **next()** must throw **NoSuchElementException**.

~~~java
E next();
~~~

Distinguish three concepts:

- **Next element:** the element the iterator will return if **next()** is called right now.
- **Last returned element:** the element retrieved by the most recent successful **next()** call.
- **Traversal position:** internal state determining which element will be the next element.

This contract does not require client code to call **hasNext()** before every **next()** call. If the caller knows for certain an element remains, it may call **next()** directly. However, standard loops should check **hasNext()** to avoid calling **next()** after data has been exhausted.

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Each loop iteration calls **next()** once, so each element is returned exactly once in a normal traversal.

## Iterator State After Each next() Call

For an index-accessible list, a simple way to model an iterator is with a **cursor** variable. This variable stores the index of the element to be returned next, not the index of the element just returned.

Suppose the initial data is:

~~~text
Index:       0       1       2
Data:      [ An ]  [ Bình ] [ Chi ]
             ^
           cursor
~~~

Progression of calls:

| Moment | Return value | cursor after operation | Next element |
|---|---|---:|---|
| Before first call | None yet | 0 | An |
| 1st next() call | An | 1 | Bình |
| 2nd next() call | Bình | 2 | Chi |
| 3rd next() call | Chi | 3 | None |
| 4th next() call | Throws NoSuchElementException | 3 | None |

After retrieving the element at **cursor**, the iterator must move **cursor** to the next position. Once at the end of the data, the iterator stays in the exhausted state and reports an error when **next()** is called.

Another way to visualize this is that the iterator always sits in the gap between two elements:

~~~text
Before retrieval:
      cursor
        |
        v
      [ A ] [ B ] [ C ]
        0     1     2

After next() returns A:
              cursor
                |
                v
      [ A ] [ B ] [ C ]
        0     1     2
~~~

For non-indexed data structures such as linked lists or on-demand generators, the state may be a reference to the current node, a reader, or a buffer. Regardless of representation, the contract semantics stay the same: return the next element and transition state so that element is not returned again on the next successful call.

## Implementing next() with a cursor

The following example creates a shelf storing elements in an **ArrayList**. The iterator keeps two indices:

- **cursor**: the position of the next element to return.
- **lastReturned**: the position of the most recently returned element, serving the **remove()** operation.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Shelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();
    private int modCount;

    public void add(E item) {
        items.add(item);
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new ShelfIterator();
    }

    private final class ShelfIterator implements Iterator<E> {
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
            return cursor < items.size();
        }

        @Override
        public E next() {
            checkForComodification();

            if (cursor >= items.size()) {
                throw new NoSuchElementException(
                    "No more elements to iterate"
                );
            }

            E item = items.get(cursor);
            lastReturned = cursor;
            cursor++;
            return item;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Must call next() first and not have removed that element yet"
                );
            }

            items.remove(lastReturned);
            modCount++;

            if (lastReturned < cursor) {
                cursor--;
            }

            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
~~~

The key lies in the order of operations inside **next()**:

1. Check whether the collection was modified outside the iterator according to the example's fail-fast policy.
2. Check whether **cursor** is still within the element bounds.
3. Retrieve the element at **cursor**.
4. Record the just-returned index into **lastReturned**.
5. Increment **cursor** exactly once.
6. Return the element to client code.

The element is retrieved before the cursor is incremented. Therefore, if element retrieval fails, the iterator has not marked a new element as returned. After successful retrieval, state is updated before the method returns the result to client code.

### Using the Iterator

~~~java
Shelf<String> shelf = new Shelf<>();
shelf.add("Object-Oriented Design");
shelf.add("Iterator Pattern");
shelf.add("Software Testing");

Iterator<String> iterator = shelf.iterator();

System.out.println(iterator.next()); // Object-Oriented Design
System.out.println(iterator.next()); // Iterator Pattern

iterator.remove();                   // Removes "Iterator Pattern"

System.out.println(iterator.next()); // Software Testing
System.out.println(iterator.hasNext()); // false
~~~

After removing the second element, the list becomes:

~~~text
Before remove(): [Object-Oriented Design, Iterator Pattern, Software Testing]
After remove():  [Object-Oriented Design, Software Testing]
~~~

The iterator adjusts **cursor** so the element after the removed element is not skipped. This is why it is necessary to distinguish the next position from the most recently returned position.

## Relationship Between next() and remove()

By the **Iterator** contract, **remove()** removes the last element returned by **next()**, if the iterator supports this operation. This is an optional operation; an iterator that does not support removal may throw **UnsupportedOperationException**.

Important state rules:

- **remove()** cannot be called before a successful **next()** call.
- After one successful **next()** call, **remove()** can be called once.
- After **remove()** has been called, another successful **next()** call must occur before calling **remove()** again.
- If the iterator supports removal, it must update its internal state so the next element is neither skipped nor returned incorrectly.

In the **ShelfIterator** example, **lastReturned = -1** indicates there is currently no valid element to remove. After **next()** returns an element, **lastReturned** receives that element's index. After **remove()** removes the element, the value is reset to **-1**.

Example:

~~~java
Iterator<String> iterator = shelf.iterator();

iterator.remove(); // IllegalStateException: next() not called yet

String first = iterator.next();
iterator.remove(); // Valid if the iterator supports remove()

iterator.remove(); // IllegalStateException: next() not called again
~~~

If the removed element precedes **cursor**, the indices of subsequent elements decrease by one. Therefore, the iterator must decrement **cursor** by one. Forgetting to adjust it can cause the next **next()** call to skip an element.

## Handling Exhausted Elements

When no elements remain, **hasNext()** returns **false**. If client code still calls **next()**, the iterator must throw **NoSuchElementException**.

~~~java
List<String> empty = List.of();
Iterator<String> iterator = empty.iterator();

System.out.println(iterator.hasNext()); // false
iterator.next(); // NoSuchElementException
~~~

Once exhausted, calling **next()** multiple times must continue throwing **NoSuchElementException**. The iterator must not wrap back to the beginning of the list, return the last element again, or return a sentinel value to indicate the end.

Do not use **null** as an end-of-data signal. A collection can hold **null** as a valid element. The iterator must return **null** as an ordinary element if that is the next piece of data; only the exhausted state leads to **NoSuchElementException**.

~~~java
List<String> values = new ArrayList<>();
values.add(null);

Iterator<String> iterator = values.iterator();

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // null: valid element
System.out.println(iterator.hasNext()); // false
iterator.next();                        // NoSuchElementException
~~~

Distinguishing the return value from traversal state enables client code to handle empty data, data containing **null**, and the terminal state.

## Lazy Iterators and Lookahead State

Not every iterator takes elements from an existing array or list. An iterator may read data from a file, result pages, a sequence generator, or an external data source. In that case, obtaining the next element may require reading or computing data.

A lazy implementation often uses a buffer to hold a pre-read element. A **ready** variable can distinguish whether the buffer holds an element, because the stored element itself may be **null**.

~~~java
private E buffered;
private boolean ready;

public boolean hasNext() {
    if (!ready && sourceHasNext()) {
        buffered = readNextFromSource();
        ready = true;
    }
    return ready;
}

public E next() {
    if (!hasNext()) {
        throw new NoSuchElementException();
    }

    E result = buffered;
    buffered = null;
    ready = false;
    return result;
}
~~~

In this model, **hasNext()** may read ahead from the source, but it must keep the element in the buffer. Multiple calls to **hasNext()** must not lose that element. When **next()** is called, the iterator returns the stored element and clears the buffer state to prepare for the next read.

If you omit the **ready** variable and only check **buffered != null**, the iterator will mishandle cases where the data source genuinely returns **null**. Data presence must be represented independently of data value.

## Modifying the Collection During Traversal

Iterator state usually relies on the size or structure of the collection. If the collection is modified externally while the iterator is active, the traversal position may no longer correspond to the original data.

Java does not require every iterator to react identically when the underlying collection is modified outside the operations supported by the iterator. Some iterators are fail-fast and may throw **ConcurrentModificationException**. Other iterators use snapshots or a weakly consistent policy to support concurrent updates under their own contract.

In the **ShelfIterator** example, **expectedModCount** records the number of structural modifications at the time the iterator was created. Each **add()** or **remove()** updates **modCount**. If other code modifies the shelf while the iterator is traversing, the next check can detect the mismatch and throw **ConcurrentModificationException**.

~~~java
Shelf<String> shelf = new Shelf<>();
shelf.add("A");

Iterator<String> iterator = shelf.iterator();
shelf.add("B"); // Modifies the collection outside the iterator

iterator.next(); // ConcurrentModificationException in this example
~~~

Fail-fast is only a best-effort programming bug detection mechanism. It does not guarantee detection of all concurrent modifications, does not provide thread synchronization, and does not make a collection thread-safe. If concurrent access is needed, choose a collection whose contract matches your application's requirements.

## Common Mistakes When Implementing next()

| Mistake | Consequence | Fix |
|---|---|---|
| Incrementing **cursor** inside **hasNext()** | Merely checking if elements remain skips elements. | Only change position when **next()** successfully returns an element. |
| Forgetting to increment **cursor** in **next()** | One element is returned infinitely. | Advance state once after retrieving the element. |
| Incrementing **cursor** before confirming data remains | State can go out of valid bounds. | Check for exhaustion before accessing elements. |
| Returning **null** when exhausted | Client code cannot distinguish a null element from the end. | Throw **NoSuchElementException**. |
| Failing to adjust cursor after remove() | The element following the removed element may be skipped. | Decrement cursor when the removed element precedes cursor. |
| Allowing consecutive remove() calls | Can delete the wrong element or delete the same element twice. | Invalidate lastReturned after removal. |
| Sharing cursor state across multiple iterators | Traversals interfere with one another. | Each new iterator keeps its own state. |

## Testing the next() Contract

Tests must verify both return values and post-call state. Checking only the final result list can miss bugs such as advancing the pointer incorrectly or removing the wrong element.

The example below uses JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class ShelfIteratorTest {

    @Test
    void nextReturnsElementsInOrderAndAdvances() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");
        shelf.add("B");

        Iterator<String> iterator = shelf.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeAnElement() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");

        Iterator<String> iterator = shelf.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void nullIsReturnedAsAValidElement() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add(null);

        Iterator<String> iterator = shelf.iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeAdjustsTheNextPosition() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");
        shelf.add("B");
        shelf.add("C");

        Iterator<String> iterator = shelf.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeRequiresOneSuccessfulNext() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");

        Iterator<String> iterator = shelf.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");

        Iterator<String> iterator = shelf.iterator();
        shelf.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

These cases verify:

1. **next()** returns elements in order and advances position.
2. **hasNext()** can be called multiple times without consuming an element.
3. **null** is handled as data, not as an end marker.
4. **remove()** deletes the most recently returned element and adjusts the next element's position.
5. **remove()** respects valid state after each **next()** call.
6. The example's fail-fast iterator detects external structural modifications.

For lazy iterators, add tests for an empty source, a single-element source, a source with **null** elements, consecutive **hasNext()** calls, and a source throwing an error while reading.

## Self-Check Process When Writing next()

Before finalizing an iterator, ask yourself:

- Which element does **next()** retrieve in the current state?
- After a successful call, what state must change?
- If no elements remain, what exception does the method throw?
- If the next element is **null**, does the iterator return that exact value?
- If the iterator supports **remove()**, does it accurately remember the most recently returned element?
- When removing an element, is the next element's position adjusted?
- If the collection is modified externally, under what policy does the iterator react?
- Do two iterators created from the same aggregate maintain independent state?

**next()** is the most critical state transition point of an iterator. When the method returns the right element, updates position once, and clearly handles exhaustion, client code can iterate sequentially without knowing the internal storage structure.
