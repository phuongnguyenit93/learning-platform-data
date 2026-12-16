# Ensuring Each Iterator Creation Produces Independent Traversal State

When implementing an array-backed collection yourself in Java, you need to separate two kinds of state: the data stored by the collection and the position a traversal pass has reached. The array together with its current size belongs to the collection; the index of the next element belongs to each individual iterator.

If the traversal index is placed in the collection object and all iterators share that index, two loops can alter each other's position. This bug often shows up during nested iteration, when two clients read from the same source concurrently, or when one client holds onto an iterator to continue later. The right design is for every call to **iterator()** to create a new iterator object with its own cursor.

This lesson builds an array-backed collection, implements independent iterators, analyzes which data is shared, and tests interleaved traversal passes as well as edge cases.

## 1. Distinguishing the Data Source from Traversal State

An array-based collection may hold:

- The array containing the elements.
- The number of currently valid elements.
- Structural modification tracking information, if supporting modification detection during traversal.

A forward one-way iterator must maintain its own state:

- **cursor**: the index of the next element to be returned.
- **expectedModCount**: the structural version recorded by the iterator at creation time, if using a fail-fast mechanism.

Each iterator references the same collection, yet their cursors are independent.

~~~mermaid
flowchart TD
    A["ArraySequence<br/>elements[] and size"] --> B["First iterator<br/>cursor = 0"]
    A --> C["Second iterator<br/>cursor = 0"]
    A --> D["Third iterator<br/>cursor = 0"]
    B --> E["Read from the same source array"]
    C --> E
    D --> E
~~~

When the first iterator calls **next()**, only the first iterator's cursor increments. The cursors of the second and third iterators remain unchanged. This is a prerequisite for traversal passes to be interleaved or nested.

## 2. The Bug of Sharing cursor Inside the Collection

An incorrect implementation stores cursor in the collection object:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class BrokenArraySequence<E> implements Iterable<E> {
    private final Object[] elements;
    private final int size;
    private int cursor; // Wrong: traversal state is shared

    BrokenArraySequence(E[] source) {
        this.elements = source;
        this.size = source.length;
    }

    @Override
    public Iterator<E> iterator() {
        cursor = 0;
        return new Iterator<E>() {
            @Override
            public boolean hasNext() {
                return cursor < size;
            }

            @SuppressWarnings("unchecked")
            @Override
            public E next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return (E) elements[cursor++];
            }
        };
    }
}
~~~

The problem does not lie in using an array. The problem is that every call to **iterator()** resets a shared cursor. If the first iterator has read one element and a second iterator is then created, the shared cursor goes back to the beginning and alters the first iterator's state. If both call **next()**, they keep advancing a single shared index.

An iterator cannot represent an independent traversal pass if its current position is stored in another object that is also used by the remaining iterators.

## 3. Implementing ArraySequence with a Dedicated cursor per Iterator

The following example creates a simple collection capable of adding elements to an array. Each call to **iterator()** returns a new anonymous object. The **cursor** variable lives inside that object, so every iterator owns its own traversal position.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    public ArraySequence(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity must not be negative");
        }
        this.elements = new Object[initialCapacity];
    }

    public int size() {
        return size;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity > elements.length) {
            int newCapacity = elements.length == 0 ? 1 : elements.length * 2;
            if (newCapacity < minCapacity) {
                newCapacity = minCapacity;
            }
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    @Override
    public Iterator<E> iterator() {
        final int expectedModCount = modCount;

        return new Iterator<E>() {
            private int cursor = 0;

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
            public E next() {
                checkForComodification();
                if (cursor >= size) {
                    throw new NoSuchElementException();
                }
                return elementAt(cursor++);
            }
        };
    }
}
~~~

### 3.1. Why Must cursor Reside Inside the Iterator?

Each call to **iterator()** performs two key actions:

1. Captures the current **expectedModCount** so the iterator knows which structural version it started reading.
2. Creates a new iterator instance in which **cursor** starts at 0.

The **cursor** variable is a field of the anonymous iterator object. Because each method invocation creates a new object, cursors never collide or overwrite one another.

The collection still shares the array and size across iterators. Sharing the data source does not cause traversal positions to be shared.

### 3.2. Role of expectedModCount

The example uses **modCount** to illustrate the fail-fast mechanism:

- **modCount** increments when the collection structure changes, such as when adding an element.
- The iterator records the current version into **expectedModCount** when created.
- **hasNext()** and **next()** verify that the two values are still equal.
- If the versions differ, the iterator throws **ConcurrentModificationException**.

This is the policy implemented in the example. Another implementation might not use fail-fast, or might check at different points. Fail-fast is only best-effort detection; it does not turn the collection into a thread-safe structure and does not guarantee detecting every concurrent modification.

## 4. Observing Two Iterators Operating Independently

Create two iterators from the same collection and interleave operations:

~~~java
ArraySequence<Integer> numbers = new ArraySequence<>(2);
numbers.add(10);
numbers.add(20);
numbers.add(30);

Iterator<Integer> first = numbers.iterator();
Iterator<Integer> second = numbers.iterator();

System.out.println(first.next());  // 10
System.out.println(first.next());  // 20
System.out.println(second.next()); // 10
System.out.println(first.next());  // 30
System.out.println(second.next()); // 20
~~~

The output shows that the first iterator has reached the third element while the second iterator has only reached the second element. Both objects read the same array yet maintain separate progress.

Calling **iterator()** again also starts a new traversal pass from the beginning:

~~~java
Iterator<Integer> third = numbers.iterator();
System.out.println(third.next()); // 10
~~~

There is no need to reset the old iterator's cursor. The new cursor belongs to the newly created object.

### 4.1. Nested Traversal

An important test is using the same collection in an outer loop and an inner loop:

~~~java
ArraySequence<Integer> values = new ArraySequence<>(2);
values.add(1);
values.add(2);

for (Integer outer : values) {
    for (Integer inner : values) {
        System.out.println(outer + ":" + inner);
    }
}
~~~

Output:

~~~text
1:1
1:2
2:1
2:2
~~~

The **for-each** loop creates an iterator each time traversal begins. Because **ArraySequence.iterator()** always creates a fresh cursor, the inner loop does not disturb the outer loop's progress.

Note that **Iterable** in general does not automatically guarantee that every implementation provides independent passes or can be iterated indefinitely. That is behavior a repeatable-traversal collection like **ArraySequence** must deliberately design for and document in its contract.

## 5. Independent Traversal State Does Not Mean Data Is Copied

Two iterators have independent cursors, yet in the example above they still read the same **elements** array. Distinguish carefully:

| Component | Separate per Iterator? | Meaning |
|---|---|---|
| **elements** array | No | Shared data source of the collection. |
| **size** | No | Current number of elements in the collection. |
| **cursor** | Yes | Next position of each traversal pass. |
| **expectedModCount** | Yes | Structural version recorded by each iterator. |

Because the data is shared, two iterators are not two independent snapshots. In the example, if an element is added to the collection after iterators were created, the older iterators will detect the version mismatch and throw **ConcurrentModificationException** on their next check. An iterator created after that insertion will start from the beginning with the new version.

If elements in the array are mutable objects, both iterators also return references to the exact same objects. Modifying an object's internal state can be observed across both traversal passes. Separate cursors do not imply deep copying of elements.

If the business requirement is that each iterator must see a fixed snapshot of the data, you must copy the array when creating the iterator or use a separate snapshot structure. That increases time and memory cost, typically O(n) per snapshot. Create snapshots only when the application's consistency contract requires it.

## 6. Complexity and Cost

For an index-based array iterator:

| Operation | Typical Cost | Reason |
|---|---:|---|
| Calling **iterator()** | O(1) | Allocates one iterator object and initializes cursor. |
| **hasNext()** | O(1) | Compares cursor with size after version check. |
| **next()** | O(1) | Reads the element at index cursor and increments cursor. |
| Traversing n elements | O(n) | Each element is retrieved once. |
| Creating an array snapshot | O(n) | Copies the element references. |

A typical iterator requires only O(1) auxiliary memory for cursor and version info. Each traversal pass has its own iterator object; elements are not copied merely because an iterator is created.

If very many iterators are created on a hot path, object allocation may show up in a profiler. Measure before optimizing. Do not reuse a shared cursor to avoid allocation, because doing so breaks nested traversal and concurrent use by multiple clients.

## 7. Testing Independent State and Edge Cases

Tests must prove that each iterator has its own progress and that the contract still holds at array boundaries.

### 7.1. Two Iterators Have Independent Cursors

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ArraySequenceTest {
    @Test
    void eachIteratorHasItsOwnCursor() {
        ArraySequence<Integer> values = new ArraySequence<>(2);
        values.add(10);
        values.add(20);

        Iterator<Integer> first = values.iterator();
        Iterator<Integer> second = values.iterator();

        assertEquals(Integer.valueOf(10), first.next());
        assertEquals(Integer.valueOf(10), second.next());
        assertEquals(Integer.valueOf(20), first.next());
        assertEquals(Integer.valueOf(20), second.next());
        assertFalse(first.hasNext());
        assertFalse(second.hasNext());
    }
}
~~~

### 7.2. Repeated Traversal Starts from the Beginning

~~~java
@Test
void eachNewForEachStartsAtTheFirstElement() {
    ArraySequence<Integer> values = new ArraySequence<>(2);
    values.add(1);
    values.add(2);

    List<Integer> firstPass = new ArrayList<>();
    List<Integer> secondPass = new ArrayList<>();

    for (Integer value : values) {
        firstPass.add(value);
    }
    for (Integer value : values) {
        secondPass.add(value);
    }

    assertEquals(Arrays.asList(1, 2), firstPass);
    assertEquals(firstPass, secondPass);
}
~~~

Snippets 7.2–7.7 are additional methods placed inside the same **ArraySequenceTest** class; insert them before the class's closing brace in Section 7.1. The required imports are already declared there.

### 7.3. Nested Loops Do Not Skew the Cursor

~~~java
@Test
void nestedLoopsUseIndependentIterators() {
    ArraySequence<Integer> values = new ArraySequence<>(2);
    values.add(1);
    values.add(2);
    List<String> pairs = new ArrayList<>();

    for (Integer outer : values) {
        for (Integer inner : values) {
            pairs.add(outer + ":" + inner);
        }
    }

    assertEquals(Arrays.asList("1:1", "1:2", "2:1", "2:2"), pairs);
}
~~~

### 7.4. Empty Collection and Exhausted Iterator

~~~java
@Test
void emptyIteratorHasNoNextAndNextThrows() {
    ArraySequence<Integer> values = new ArraySequence<>(0);
    Iterator<Integer> iterator = values.iterator();

    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
~~~

### 7.5. Single-Element Collection Must End Right After One next()

~~~java
@Test
void singleElementIteratorReturnsExactlyOneElement() {
    ArraySequence<Integer> values = new ArraySequence<>(1);
    values.add(42);
    Iterator<Integer> iterator = values.iterator();

    assertTrue(iterator.hasNext());
    assertEquals(Integer.valueOf(42), iterator.next());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
~~~

### 7.6. A null Element Must Not Be Mistaken for Exhaustion

The iterator must rely on **cursor** and **size** to tell whether elements remain. Do not use a null value as a termination marker, because the collection may allow storing null:

~~~java
@Test
void nullIsStillAnElement() {
    ArraySequence<String> values = new ArraySequence<>(1);
    values.add(null);
    Iterator<String> iterator = values.iterator();

    assertTrue(iterator.hasNext());
    assertNull(iterator.next());
    assertFalse(iterator.hasNext());
}
~~~

### 7.7. Detecting Structural Modification Under the Example's Policy

~~~java
@Test
void structuralChangeInvalidatesAnExistingIterator() {
    ArraySequence<Integer> values = new ArraySequence<>(2);
    values.add(1);
    values.add(2);

    Iterator<Integer> oldIterator = values.iterator();
    values.add(3);

    assertThrows(ConcurrentModificationException.class,
            oldIterator::hasNext);

    Iterator<Integer> newIterator = values.iterator();
    assertEquals(Integer.valueOf(1), newIterator.next());
}
~~~

This test verifies the fail-fast policy of **ArraySequence** in the example. Do not generalize it into a requirement that every iterator in Java must throw **ConcurrentModificationException** when a collection changes.

## 8. Decisions to Document Explicitly in the API

When publishing an array-based data type implementing **Iterable<E>**, specify clearly:

1. Does every call to **iterator()** create a new iterator and a new cursor?
2. Do traversal passes share current data or read a snapshot?
3. Will structural modifications while an iterator is active be rejected, reflected, or unsupported?
4. Does the iterator support **remove()**?
5. Does the collection allow null elements?
6. Is traversal order stable by array index?

A re-iterable collection should create independent traversal state for every call to **iterator()**. That state is usually small and lives inside the iterator itself, while the data array can be shared. When clearly separating per-iterator cursors from shared data, we can support interleaved loops, nested loops, and boundary behavior testing without exposing the storage structure to clients.
