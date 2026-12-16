# Implementing next() with Bounds Checking and Contract-Compliant Exceptions

## Lesson Objectives

When implementing an iterator for an array-backed collection yourself, the **next()** method must return the correct next element and properly handle the case where traversal has ended. If bounds checking is wrong or the array is accessed before checking, the program may throw an index-out-of-bounds exception instead of the exception prescribed by the Iterator contract.

The Iterator pattern lets calling code traverse elements sequentially without knowing the internal storage structure. For an array-backed collection, the iterator typically maintains a separate index called a traversal cursor. The **next()** method uses that cursor to fetch the element, advances the cursor, and reports an error when no elements remain.

After this lesson, you will be able to:

- Explain the boundary condition that must be checked before reading the array.
- Implement **next()** to return the element and update the cursor exactly once.
- Throw **NoSuchElementException** when the iterator has run out of elements.
- Distinguish the collection's logical size from the array's capacity.
- Handle **null** elements, empty collections, and structural modifications during traversal.
- Test edge cases to ensure the iterator adheres to the Java contract.

The examples use Java 11 or higher. The testing section uses JUnit 5.

## 1. The Contract of next()

The **Iterator<E>** interface defines two cooperating operations:

- **hasNext()** indicates whether a next element exists.
- **next()** returns the next element and advances the traversal state. If no elements remain, the method must throw **NoSuchElementException**.

This means **next()** must guard element access on its own. Calling code usually checks **hasNext()** first, but the contract does not require callers to call **hasNext()** before every call to **next()**. Callers may invoke **next()** directly; if no elements remain, the iterator must still throw the proper exception.

Example of a valid call sequence:

~~~java
Iterator<String> iterator = List.of("An", "Bình").iterator();

String first = iterator.next();
String second = iterator.next();

// The next call throws NoSuchElementException.
String third = iterator.next();
~~~

In the example above, the first two calls return elements. The third call must not access an out-of-range position and let the array throw **ArrayIndexOutOfBoundsException**. The iterator must actively check its state and throw **NoSuchElementException**.

| Iterator State | Result of next() |
|---|---|
| At least one element remains | Returns the next element, cursor increments by one |
| At the last element | Returns the last element; cursor moves to the position after the last element |
| No elements remain | Throws NoSuchElementException |
| Next element is null and the source allows it | Returns null as a normal element value |

**NoSuchElementException** indicates that the iterator has no more elements to return. This is the contract-defined termination signal, independent of the type or value of the elements.

## 2. Distinguishing Logical Size and Array Capacity

An array-backed collection typically has two quantities:

- **capacity** is the number of slots the current array can store.
- **size** is the number of elements that actually belong to the collection.

For example, a collection may allocate an array of eight slots while having added only three elements. In that case:

- capacity equals 8;
- size equals 3;
- valid element positions in the collection are from 0 to 2.

The iterator must rely on **size**, not on the array length. If **elements.length** is used as the condition for remaining elements, the iterator may return unused slots. Those slots usually contain **null** and are not actual elements of the collection.

Illustration:

~~~java
Object[] elements = new Object[8];
elements[0] = "An";
elements[1] = "Bình";
elements[2] = "Chi";

int size = 3;
~~~

The array has eight slots, but only the first three elements belong to the collection. The correct condition to know whether the iterator has remaining elements is:

~~~java
cursor < size
~~~

This condition also determines the exact termination point: when cursor equals size, all valid elements have been traversed.

## 3. Safe Implementation Sequence for next()

A **next()** method for an array-based iterator should perform its steps in order:

1. Check the iterator's state if the collection enforces a structural-modification detection policy.
2. Check whether cursor has reached size.
3. If exhausted, throw **NoSuchElementException** immediately.
4. Read the element at position cursor.
5. Increment cursor exactly once.
6. Return the element that was read.

Core code:

~~~java
@Override
public E next() {
    if (cursor >= size) {
        throw new NoSuchElementException();
    }

    E element = elements[cursor];
    cursor++;
    return element;
}
~~~

In a generic implementation, **elements** may be an **Object[]** array, so returning type E requires a controlled cast. The full implementation below demonstrates this.

### Why Check Before Accessing?

The following snippet is unsafe:

~~~java
@Override
public E next() {
    E element = elements[cursor++];
    if (cursor > size) {
        throw new NoSuchElementException();
    }
    return element;
}
~~~

It accesses the array and increments cursor before checking the boundary. If cursor already equals size, the read has occurred at a position that does not belong to the collection. For an array whose capacity is larger than size, the bug is even harder to notice: the program may return an unused slot instead of throwing an exception.

Another incorrect version:

~~~java
@Override
public E next() {
    if (cursor > size) {
        throw new NoSuchElementException();
    }
    return elements[cursor++];
}
~~~

The condition **cursor > size** misses the case where cursor equals size, which is precisely the exhausted state. The correct condition is **cursor >= size**.

Do not rely on an exception raised automatically by array indexing. The iterator is responsible for upholding its own contract, so it must perform bounds checking against the logical size before reading data.

## 4. Complete Example: Array-Backed Collection and Nested Iterator

The following example builds a simple collection. The collection stores elements in an **Object[]** array, grows capacity automatically when needed, and returns a new iterator each time **iterator()** is called.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArrayBackedCollection<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public ArrayBackedCollection() {
        this(8);
    }

    public ArrayBackedCollection(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity cannot be negative");
        }
        elements = new Object[initialCapacity];
    }

    public int size() {
        return size;
    }

    public void add(E element) {
        ensureCapacity();
        elements[size] = element;
        size++;
        modCount++;
    }

    private void ensureCapacity() {
        if (size == elements.length) {
            int newCapacity = elements.length == 0
                    ? 1
                    : elements.length + (elements.length >> 1) + 1;

            if (newCapacity <= elements.length) {
                throw new OutOfMemoryError("Cannot grow capacity");
            }

            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    @Override
    public Iterator<E> iterator() {
        return new ArrayIterator();
    }

    private final class ArrayIterator implements Iterator<E> {
        private int cursor;
        private final int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < size;
        }

        @Override
        @SuppressWarnings("unchecked")
        public E next() {
            checkForComodification();

            if (cursor >= size) {
                throw new NoSuchElementException(
                        "Iterator has exhausted all elements"
                );
            }

            E element = (E) elements[cursor];
            cursor++;
            return element;
        }
    }
}
~~~

### Implementation Analysis

**The cursor pointer**

Each **ArrayIterator** instance has its own cursor field, initialized to 0. It points to the position of the next element to return. The cursor belongs to the iterator, not the collection, allowing two traversal passes to advance independently.

**Bounds checking**

The condition **cursor >= size** must be checked before reading **elements[cursor]**. When cursor equals size, the iterator has returned all elements. The case where cursor is greater than size is also guarded, even though a correct implementation should never produce that state.

**Incrementing cursor after reading**

The code reads the element into a local variable and then increments cursor. Writing it this way makes the order of operations explicit: if the check fails, cursor does not change; if it succeeds, exactly one element is consumed.

It can be shortened to **elements[cursor++]** after the bounds check. However, splitting the two operations into two statements makes it easier for learners to observe when reading occurs and when state is updated.

**Casting from Object[]**

The **Object[]** array enables the collection to store elements of type E without creating a generic array directly. The cast inside **next()** is placed at the retrieval site and annotated with **@SuppressWarnings("unchecked")**. Type safety is guaranteed because the API only allows adding objects of type E into the internal array and never exposes this array externally.

**Detecting structural modifications**

The example uses **modCount** to demonstrate the fail-fast mechanism. The iterator stores **expectedModCount** when created. If **add()** modifies the structure afterward, the next call to **hasNext()** or **next()** will throw **ConcurrentModificationException**.

Fail-fast is only a best-effort mechanism for detecting misuse. It does not lock the collection, does not guarantee catching every change, and does not make the collection safe under concurrent multi-threaded access.

## 5. A null Element Is Not an End Marker

If a collection allows adding **null**, the iterator must return it as a normal element. Do not use an **element == null** check to conclude traversal has ended.

~~~java
ArrayBackedCollection<String> names = new ArrayBackedCollection<>();
names.add("An");
names.add(null);
names.add("Chi");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name == null) {
        System.out.println("null element");
    } else {
        System.out.println(name);
    }
}
~~~

In this example, after returning **null**, cursor still increments and the element "Chi" is still traversed on the following step. Only **cursor >= size** signifies the end.

This is another reason not to use element values as a stopping signal. **next()** returns data; **hasNext()** and the cursor state determine whether more data exists.

## 6. Common Boundary Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using cursor > size | Misses the exhausted case at cursor == size | Use cursor >= size |
| Reading the array before checking | May throw ArrayIndexOutOfBoundsException or read an unused slot | Check before accessing |
| Using elements.length instead of size | Traverses the unused capacity region | Base bounds on logical size |
| Incrementing cursor before checking | State may be mutated even when the operation is invalid | Check first, increment only when an element is retrieved |
| Using null to terminate | Skips valid null elements | Use cursor state |
| Relying only on callers invoking hasNext() | Calling next() directly after exhaustion is unprotected | Check explicitly inside next() |
| Throwing IndexOutOfBoundsException when exhausted | Violates the termination exception prescribed by Iterator | Throw NoSuchElementException |
| Forgetting to check structural modification when fail-fast was chosen | Iterator may read data against an invalid state | Compare modCount with expectedModCount |

Remember that **NoSuchElementException** and **ConcurrentModificationException** represent two different situations. The first exception signals that the iterator has run out of elements. The second signals that the iterator detected that the backing structure was modified outside what it allows.

## 7. Testing next() with JUnit 5

A good test suite must verify both returned values and exceptions. In particular, do not only test that a for-each loop finishes; call **next()** directly at boundary states.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ArrayBackedCollectionTest {

    @Test
    void nextOnEmptyCollectionThrowsNoSuchElementException() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>(0);
        Iterator<String> iterator = values.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextReturnsEachElementAndThenThrows() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        ArrayBackedCollection<Integer> values =
                new ArrayBackedCollection<>();
        values.add(42);

        Iterator<Integer> iterator = values.iterator();

        assertEquals(42, iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextReturnsNullAsAValidElement() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");
        values.add(null);
        values.add("C");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void repeatedHasNextDoesNotAdvanceCursor() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void structuralModificationTriggersFailFastCheck() {
        ArrayBackedCollection<String> values =
                new ArrayBackedCollection<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();
        values.add("B");

        assertThrows(ConcurrentModificationException.class,
                iterator::next);
    }
}
~~~

The tests above verify:

- An empty collection returns no elements and **next()** throws the right exception.
- The last element is still returned normally; the exception only occurs on the subsequent call.
- Callers are not required to call **hasNext()** before **next()**.
- A **null** element does not terminate the traversal pass.
- Calling **hasNext()** multiple times does not advance cursor.
- When the collection is structurally modified, the fail-fast example detects the change.

In a real project, add tests for capacity growth, multiple traversal passes over the same collection, and API-supported modification operations. If the iterator supports **remove()**, test removing the most recently returned element, calling remove before next, and calling remove twice in a row.

## 8. Checklist When Writing next()

Before finalizing an array-based iterator, verify:

1. Does cursor start at the first position of the valid data region?
2. Is the termination condition based on size rather than capacity?
3. Does **next()** check bounds before accessing the array?
4. Does the case where cursor equals size throw **NoSuchElementException**?
5. When elements are exhausted, is cursor left unchanged?
6. When retrieval succeeds, does cursor increment exactly once?
7. Are **null** elements returned normally if the source allows them?
8. Does **next()** guard itself when the caller does not call **hasNext()** first?
9. Is the collection modification policy defined and tested?
10. Is the exhaustion exception distinguished from the exception caused by source modification?

## Self-Assessment

1. Why must **next()** check cursor before reading the array?
2. When capacity is 8 but size is 3, what condition determines whether the iterator has remaining elements?
3. If cursor equals size, what exception must **next()** throw?
4. Why should you not rely on **ArrayIndexOutOfBoundsException** to signal exhaustion?
5. Must callers always invoke **hasNext()** before each call to **next()**?
6. If the next element is **null**, how must the iterator handle it?
7. Why must cursor be incremented only after bounds checking?
8. How does **ConcurrentModificationException** differ in meaning from **NoSuchElementException**?

**Suggested answers:** Check before reading so the code does not access positions outside the valid data region and so the iterator throws the proper **NoSuchElementException**. The condition for remaining elements is **cursor < size**, not a comparison against capacity. When cursor equals size, traversal has ended. The iterator must guard itself inside **next()** because the contract does not require callers to always call **hasNext()** first. A **null** value can still be a valid element. Increment cursor only after confirming an element remains and retrieving its value. **ConcurrentModificationException** reports that the source was modified in a way detectable by the iterator; **NoSuchElementException** reports that no elements remain to return.
