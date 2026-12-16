# Returning Null on Exhaustion or Throwing the Wrong Exception

A common mistake when implementing **Iterator<E>** yourself is returning **null** when there are no more elements. This approach may look convenient because callers can treat null as an end marker, but it breaks Java's contract: null can be a valid element, whereas **next()** must throw **NoSuchElementException** when no elements remain.

A related mistake is using the wrong exception type. For example, throwing **IllegalStateException** when the iterator is exhausted, or throwing **NoSuchElementException** when the caller invokes **remove()** at the wrong time. Each exception describes a different condition; using the wrong one makes error handling harder for clients and leaves the API incompatible with Java Collections Framework expectations.

This lesson distinguishes null as data from the exhausted traversal state, shows how to write a compliant iterator, and systematizes the exceptions required for common operations.

## 1. Why Can't Null Signal the End of Data?

The **Iterator<E>** contract separates two questions:

- **hasNext()** answers whether there is another element to retrieve.
- **next()** returns the next element; if no elements remain, it throws **NoSuchElementException**.

The return value of **next()** can be null if the data source permits null. Therefore, null does not mean "exhausted" in the iterator contract.

Consider a list:

~~~java
List<String> names = Arrays.asList("An", null, "Binh");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

The loop must process all three elements, where the second element is null. If a client writes a loop that retrieves elements and stops when the value is null, it will stop at the null element and skip "Binh". The right way to iterate is to check **hasNext()**, then retrieve the element with **next()**.

### 1.1. Two Distinct States

| State | hasNext() | next() |
|---|---|---|
| Non-null element remaining | true | Returns the element |
| Valid null element remaining | true | Returns null |
| No elements remaining | false | Throws **NoSuchElementException** |

An iterator does not need a sentinel value to indicate exhaustion. It maintains internal state such as a cursor, remaining element count, or an exhausted flag. **hasNext()** exposes that state to the caller.

### 1.2. Example of a Broken Implementation

~~~java
// Wrong: null is both potentially valid data and used as an end marker.
public E next() {
    if (cursor >= elements.length) {
        return null;
    }
    return elements[cursor++];
}
~~~

This implementation violates the contract when data runs out. Callers cannot distinguish a valid null element from the exhausted state, and code does not receive the exception specified by **Iterator.next()**.

## 2. The Right Approach: Check Dedicated State

For a data source whose element count can be determined, the simplest approach is to store a cursor and compare it against the source size.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class NullableListIterator<E> implements Iterator<E> {
    private final List<E> elements;
    private int cursor;

    NullableListIterator(List<? extends E> source) {
        Objects.requireNonNull(source, "source");
        this.elements = new ArrayList<>(source);
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements");
        }
        return elements.get(cursor++);
    }
}
~~~

This implementation can return null as a normal element. Exhaustion is determined by the cursor reaching the source size, independent of element values.

Usage example:

~~~java
List<String> source = Arrays.asList("An", null, "Binh");
Iterator<String> iterator = new NullableListIterator<>(source);

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

All three iterations are processed. Once the cursor reaches the end, **hasNext()** returns false; if the caller still invokes **next()**, the iterator throws **NoSuchElementException**.

### 2.1. hasNext() Must Not Consume Elements

Another bug is advancing the cursor inside **hasNext()**:

~~~java
// Wrong: each check skips an element.
public boolean hasNext() {
    return cursor++ < elements.size();
}
~~~

Clients may call **hasNext()** multiple times before **next()**. Repeated checks must report the same state as long as the iterator has not been acted upon; they must not consume elements on their own.

In a cursor-based iterator, **hasNext()** should only check the condition. **next()** is what retrieves the element and advances the cursor.

### 2.2. Lazy Data Sources Need a Separate Buffer Flag

A lazy iterator may have to read ahead from the source to know whether another element exists. In that case, **hasNext()** may load an element into a buffer, but there must be a separate flag indicating that the buffer currently holds data. Do not use a null value in the buffer to determine whether the buffer is empty.

Model example:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

interface ElementSource<E> {
    boolean hasNext();
    E readNext();
}

final class BufferedIterator<E> implements Iterator<E> {
    private final ElementSource<E> source;
    private boolean ready;
    private E buffered;

    BufferedIterator(ElementSource<E> source) {
        this.source = Objects.requireNonNull(source);
    }

    @Override
    public boolean hasNext() {
        if (!ready) {
            if (!source.hasNext()) {
                return false;
            }
            buffered = source.readNext();
            ready = true;
        }
        return true;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        E result = buffered;
        buffered = null;
        ready = false;
        return result;
    }
}
~~~

In this example, **ready** is the signal that the buffer holds an element. The **buffered** value can be null while the iterator still knows that an element is waiting to be returned.

**ElementSource<E>** in the example is an abstraction with separate **hasNext()** and **readNext()** methods; it does not use null to signal exhaustion. If the underlying source only has a single method that returns null when data runs out, that source cannot simultaneously represent a valid null element. The source protocol must be changed to return a separate presence state, for example a result containing **present** and **value**.

Do not use **Optional.ofNullable(value)** if you need to distinguish "a null element is present" from "no element is present": **Optional.ofNullable(null)** produces **Optional.empty()**, erasing that distinction. Optional is suitable when null is not a valid data value of the source.

## 3. Choosing the Right Exception for the Right Condition

Iterator exceptions are not interchangeable. Callers may rely on the exception type to determine whether an error comes from traversal state, operation state, or implementation policy.

| Condition | Correct exception or result | Meaning |
|---|---|---|
| No elements left when calling **next()** | **NoSuchElementException** | Traversal is exhausted |
| Calling **remove()** before **next()**, or twice in a row | **IllegalStateException** if remove is supported | Invalid operation state |
| Implementation does not support **remove()** | **UnsupportedOperationException** | Optional operation is unsupported |
| Passing a null action to **forEachRemaining()** | **NullPointerException** | Required argument is null |
| Fail-fast iterator detects external structural modification | May throw **ConcurrentModificationException** | Unexpected modification detected |
| Initial **ListIterator** index out of valid range | **IndexOutOfBoundsException** | Invalid starting position |

### 3.1. NoSuchElementException When the Iterator Is Exhausted

**NoSuchElementException** is the right exception when the caller requests the next element but the iterator has none left:

~~~java
Iterator<String> iterator = Collections.<String>emptyList().iterator();

assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

This exception must also be thrown when the caller invokes **next()** repeatedly after all elements have been retrieved. The iterator should not return null, return the last element again, or throw **IllegalStateException** for exhaustion.

### 3.2. IllegalStateException When remove() Is Called at the Wrong Time

For an iterator that supports removal, **remove()** is valid only after a successful **next()** call and may be called only once per returned element:

~~~java
List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
Iterator<String> iterator = values.iterator();

assertThrows(IllegalStateException.class, iterator::remove);

iterator.next();
iterator.remove();

assertThrows(IllegalStateException.class, iterator::remove);
~~~

These two invalid calls do not mean the implementation lacks removal support. They violate the call-state contract of the operation. For **ListIterator**, the valid preceding move can be either **next()** or **previous()**.

### 3.3. UnsupportedOperationException When the Operation Is Not Supported

An iterator may not support removal. In that case, calling **remove()** throws **UnsupportedOperationException**, even if the caller just invoked **next()**:

~~~java
List<String> values = Collections.unmodifiableList(
        Arrays.asList("An", "Binh"));
Iterator<String> iterator = values.iterator();

iterator.next();
assertThrows(UnsupportedOperationException.class, iterator::remove);
~~~

Do not convert this error into **IllegalStateException**. One states that the operation is disallowed by the implementation; the other states that the call state for the operation is invalid.

### 3.4. ConcurrentModificationException Is Not an Exhaustion Exception

For fail-fast iterators such as **ArrayList**'s iterator, structurally modifying the collection outside the iterator can cause the iterator to throw **ConcurrentModificationException**:

~~~java
List<String> values = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = values.iterator();

iterator.next();
values.add("Lan");

assertThrows(ConcurrentModificationException.class, iterator::next);
~~~

This is a best-effort detection mechanism. Not all iterators are fail-fast, and programs must not use this exception as a lock or concurrency-protection mechanism. Nor does it replace **NoSuchElementException** when the iterator is exhausted.

## 4. Do Not Collapse All Errors into a Single Generic Exception

A confusing implementation pattern is catching all exceptions and rethrowing a single type:

~~~java
// Avoid: obscures the meaning of the original error.
try {
    return delegate.next();
} catch (RuntimeException exception) {
    throw new IllegalStateException("Iterator failed", exception);
}
~~~

This snippet turns **NoSuchElementException**, **ConcurrentModificationException**, and other errors into **IllegalStateException**. Callers lose the ability to distinguish an exhausted iterator from a modified collection or another runtime failure.

If a wrapper needs to add context, preserve the contract's exception type whenever possible. Only translate exceptions when the wrapper API has an explicit contract specifying that translation and preserves the original cause.

An iterator should also never return a dummy element after catching an error. If the source cannot supply the next element, propagate the appropriate error or terminate according to the published protocol; do not use null to mask failures.

## 5. Testing Contracts and Exceptions with JUnit 5

The tests below verify valid null elements, the exhausted state, repeated **hasNext()** calls, and the distinctions among **NoSuchElementException**, **IllegalStateException**, and **UnsupportedOperationException**.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IteratorNullAndExceptionTest {
    @Test
    void nullIsReturnedAsAValidElement() {
        List<String> values = Arrays.asList("An", null, "Binh");
        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void exhaustedIteratorThrowsNoSuchElementExceptionEveryTime() {
        Iterator<String> iterator = Collections.singletonList("only").iterator();

        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeTheNextElement() {
        Iterator<String> iterator = Arrays.asList("An", "Binh").iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
    }

    @Test
    void removeBeforeNextAndRepeatedRemoveAreIllegalStates() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void unsupportedRemoveUsesUnsupportedOperationException() {
        List<String> values =
                Collections.unmodifiableList(Arrays.asList("An", "Binh"));
        Iterator<String> iterator = values.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void nullSourceCanBeRejectedAtTheApiBoundary() {
        assertThrows(NullPointerException.class,
                () -> new NullableListIterator<String>(null));
    }
}
~~~

The last test checks the constructor policy of **NullableListIterator** from Section 2. If you place the example class and test class in separate files, put them in the same package or adjust the constructor to public according to the actual API visibility.

## 6. Review Checklist for Custom Iterators

When reviewing an implementation, check the following questions:

| Question | Required behavior |
|---|---|
| Does the source allow null elements? | If yes, **next()** must return null as normal data |
| How is exhaustion determined? | Use a cursor, size, source state, or a separate flag; do not infer it from element values |
| Does **hasNext()** advance the cursor? | No; repeated calls must not consume data |
| What happens when **next()** is called after exhaustion? | Throws **NoSuchElementException** |
| What happens when **remove()** is called before next or twice in a row? | Throws **IllegalStateException** if remove is supported |
| What if the implementation does not support remove? | Throws **UnsupportedOperationException** |
| What if the collection is modified outside the iterator? | Follows the collection's contract; fail-fast if supported by the implementation, without relying on it for synchronization |
| What if a wrapper catches a runtime exception? | Do not lose the contract-specified exception type without an explicit API reason |

## 7. Key Takeaways

- Null can be an element; do not use null to signal that an iterator is exhausted.
- **hasNext()** answers whether data remains; **next()** retrieves the data.
- When exhausted, **next()** throws **NoSuchElementException**.
- **IllegalStateException** describes an invalid operation-call state, such as calling remove before next.
- **UnsupportedOperationException** describes an optional operation not supported by the implementation.
- **ConcurrentModificationException** may report external structural modification in fail-fast implementations; it is not a locking mechanism.
- Do not collapse all errors into one generic exception if doing so breaks the iterator's contract.

A reliable iterator keeps traversal state separate from element values. When null remains treated as ordinary data, exhaustion is checked via **hasNext()**, and each failure uses the right exception type, clients can traverse safely without guessing what a return value means.
