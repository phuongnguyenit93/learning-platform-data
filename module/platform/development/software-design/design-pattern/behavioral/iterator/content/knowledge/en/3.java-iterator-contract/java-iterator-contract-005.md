# Distinguishing End of Iteration from Elements with a null Value

## Lesson Objectives

In Java, the Iterator pattern allows consuming code to traverse elements sequentially without knowing the internal storage structure. To use the **Iterator<E>** contract properly, you must clearly distinguish two situations: the traversal has ended, and the next element has the value **null**.

After this lesson, you will be able to:

- Explain the separate roles of **hasNext()** and **next()**.
- Recognize that **null** can be a valid element of a collection.
- Write loops that do not stop prematurely upon encountering a **null** element.
- Implement custom iterators capable of returning **null** while signaling completion according to the contract.
- Test empty collections, **null** elements, and calling **next()** after elements are exhausted.

Examples use Java 11 or later. When assembling snippets into a complete class, add the corresponding imports from **java.util**; test examples use JUnit 5.

## 1. The Contract of Iterator<E>

The **Iterator<E>** interface separates checking whether elements remain from retrieving an element:

- **hasNext()** returns **true** if the traversal has a next element; it returns **false** if exhausted.
- **next()** returns the next element and advances the traversal state. If no elements remain, the method must throw **NoSuchElementException**.

Therefore, **hasNext()** is the signal that determines whether traversal has ended. The return value of **next()** is the element's data, and that data can be **null** if the source allows it.

These two concepts are not interchangeable:

| Situation | hasNext() | next() |
|---|---|---|
| Regular element remains | true | Returns that element |
| Next element has value null | true | Returns null |
| Elements exhausted | false | Throws NoSuchElementException if still called |

Under Java's standard contract, an iterator does not use **null** as an end-of-iteration signal. Calling code must check **hasNext()** before calling **next()**.

### Example with a null Element

**ArrayList** permits storing **null**, so a list can hold both regular strings and **null** elements:

~~~java
List<String> names = new ArrayList<>();
names.add("An");
names.add(null);
names.add("Chi");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name == null) {
        System.out.println("Encountered null element");
    } else {
        System.out.println("Name: " + name);
    }
}
~~~

The loop above processes all three elements. When the iterator returns **null**, **hasNext()** can still return **true** because the subsequent element still exists. Only after retrieving the final element does **hasNext()** return **false**.

## 2. Why You Must Not Use next() != null to Check for Completion

A common incorrect pattern is:

~~~java
while (iterator.next() != null) {
    // Process element
}
~~~

This approach has two bugs:

1. If a valid element has the value **null**, the loop stops early and skips the elements following it.
2. If the traversal contains no **null** elements, the **next()** call after the last element will throw **NoSuchElementException**. The loop does not terminate safely.

Similarly, the snippet below is also wrong if **null** is valid data:

~~~java
String value = iterator.next();

if (value == null) {
    break;
}
~~~

The condition **value == null** only tells you the element just retrieved is **null**. It does not tell you the iterator is exhausted.

The right way is to check state before retrieving data:

~~~java
while (iterator.hasNext()) {
    String value = iterator.next();

    if (value == null) {
        handleNullElement();
        continue;
    }

    process(value);
}
~~~

If business logic treats **null** as invalid data, handle it as a specific data case: skip it, log an error, substitute a default value, or reject the input. Do not turn it into an end-of-traversal signal.

## 3. Whether null Is Permitted Depends on the Data Source

The **Iterator<E>** type does not mandate that every source must allow **null**. That rule belongs to the collection or component supplying the iterator.

For example:

~~~java
List<String> nullableNames = new ArrayList<>();
nullableNames.add("An");
nullableNames.add(null);
nullableNames.add("Chi");
~~~

**ArrayList** allows **null**, so the list's iterator can return **null** as a normal element.

Conversely, immutable collections created with **List.of()** reject **null**:

~~~java
List<String> names = List.of("An", "Chi");

// The following throws NullPointerException:
// List<String> invalid = List.of("An", null, "Chi");
~~~

You should not infer that an iterator will never return **null** merely because a specific collection currently in use forbids that value. When writing general code that accepts **Iterable<E>** or **Iterator<E>**, follow the source's contract and keep checking for completion with **hasNext()**.

If the application forbids **null** elements, you can validate data right at the input boundary:

~~~java
for (String name : names) {
    Objects.requireNonNull(name, "Name must not be null");
    process(name);
}
~~~

This is a data validity check. It does not replace checking whether the iterator has elements remaining.

## 4. Custom Iterators Must Still Support null Elements

When implementing **Iterator<E>** yourself, the terminal state should be represented by traversal state, such as the current index, a cursor, or data-structure state. Do not use the element's value to decide whether elements are exhausted.

The following example iterates over an array that may contain **null**:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ArrayIterator<E> implements Iterator<E> {
    private final E[] elements;
    private int cursor;

    public ArrayIterator(E[] elements) {
        this.elements = Objects.requireNonNull(elements, "elements");
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.length;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Exhausted array traversal");
        }

        return elements[cursor++];
    }
}
~~~

Using the iterator:

~~~java
String[] values = {"An", null, "Chi"};
Iterator<String> iterator = new ArrayIterator<>(values);

while (iterator.hasNext()) {
    String value = iterator.next();

    if (value == null) {
        System.out.println("Null value at a position in the array");
    } else {
        System.out.println(value);
    }
}
~~~

In this implementation:

- **cursor < elements.length** determines whether elements remain.
- **hasNext()** only checks state; calling it multiple times does not lose elements.
- **next()** checks state before accessing the array.
- **elements[cursor++]** returns the element and then increments the index once. If that element is **null**, the value is still returned normally.
- When **cursor** equals the array length, **next()** throws **NoSuchElementException**.

The key point is that traversal state is stored separately in **cursor**. If you used **null** to mark the end, the iterator could not distinguish a real **null** element from the terminal state.

## 5. Relationship Between hasNext(), next(), and for-each

A for-each loop on an **Iterable** object uses an iterator underneath. You can understand the traversal:

~~~java
for (String name : names) {
    process(name);
}
~~~

as conceptually equivalent to:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    process(name);
}
~~~

If the list contains **null**, the **name** variable inside the loop body can receive **null**. For-each still continues until the iterator signals exhaustion. Therefore, when processing data that may contain **null**, check the element value inside the loop body and let the loop mechanism decide when to stop.

Distinguish two questions:

- **Are there elements left to retrieve?** Check with **hasNext()**.
- **What value does the retrieved element have?** Check the variable holding the result of **next()**.

Separating these two questions keeps code clear and avoids dropping data.

## 6. Testing the Contract with null and Terminal State

A reliable iterator needs to be tested on both normal and boundary cases. For this topic, prioritize the following scenarios:

| Case | Expected outcome |
|---|---|
| Empty collection | hasNext() returns false from the start |
| One regular element | Element is returned once, then hasNext() is false |
| One null element | hasNext() is true before retrieval; next() returns null |
| A null element between two other elements | Loop handles null and still retrieves the element after it |
| Multiple consecutive null elements | Each position is still traversed once |
| Calling hasNext() multiple times | Does not consume or skip elements |
| Calling next() after exhaustion | Throws NoSuchElementException |

### JUnit 5 Test Example

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IteratorNullContractTest {

    @Test
    void distinguishesNullElementFromEndOfIteration() {
        List<String> values =
                new ArrayList<>(Arrays.asList("An", null, "Chi"));

        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals("Chi", iterator.next());

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void emptyIteratorHasNoNextElement() {
        Iterator<String> iterator = new ArrayList<String>().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void customIteratorReturnsNullAndThenContinues() {
        String[] source = {"A", null, "C"};
        Iterator<String> iterator = new ArrayIterator<>(source);

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());

        assertNull(iterator.next());
        assertTrue(iterator.hasNext());

        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
~~~

The test class needs **ArrayIterator** in the same package or imported from the package containing that class.

The test does more than confirm that **next()** returns **null**. It also confirms that the iterator still reports remaining elements after the **null** value, does not skip the next element, and throws the right exception when truly exhausted.

## 7. Notes When Collections Change or Are Traversed Concurrently

Separating the completion signal from element values still holds when working with mutable or concurrent collections. However, exact behavior when the data source changes depends on that iterator's contract.

With many standard collection iterators, modifying the collection structure outside the iterator during traversal can cause the iterator to throw **ConcurrentModificationException**. This is a fail-fast mechanism meant to catch certain usage errors, not a synchronization mechanism and not a guarantee of detecting every change.

Some concurrent collections provide weakly consistent iterators or traverse over a snapshot of the data. Even with different source semantics, calling code must still use **hasNext()** to know whether the iterator has remaining elements and handle **null** according to the source's data rules. Do not use **null** to guess that a concurrent traversal has finished.

If data can be modified by another thread, read the documentation of the specific collection and clearly determine which state the traversal should reflect. Concurrency issues cannot be solved simply by checking **value == null** or rewriting the loop.

## 8. Checklist When Using Iterator<E>

Before finalizing traversal code, check:

1. Is the loop continuation condition based on **hasNext()**?
2. Does the code assume **next()** will never return **null**?
3. Does the collection or data source permit **null**?
4. When **null** is encountered, does the program handle it according to business rules while continuing traversal?
5. Does a custom iterator use a separate cursor or state to determine the end?
6. Does **next()** throw **NoSuchElementException** when no elements remain?
7. Have you tested empty collections, **null** elements at the beginning/middle/end, and multiple consecutive **null** elements?
8. If the collection can change during traversal, is that behavior defined by the source's contract?

## Self-Assessment

1. According to the **Iterator<E>** contract, which method indicates that traversal has ended?
2. Under what circumstances can an iterator return **null** from **next()**?
3. Why is the loop **while (iterator.next() != null)** not a valid completion check?
4. What must **next()** do if called when the iterator has run out of elements?
5. When implementing a custom iterator over an array containing **null** elements, what value should be relied upon to determine if elements remain?

**Suggested answers:** **hasNext()** reports whether elements remain. **next()** can return **null** if the next element is **null** and the data source permits that value. Using **next() != null** as a stopping condition skips valid null elements and can call next after exhaustion, resulting in **NoSuchElementException**. When exhausted, **next()** must throw this exception. A custom iterator should rely on traversal state such as an index, cursor, or data-structure state, not on element values.
