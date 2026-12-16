# NoSuchElementException When next() Is Called After the Last Element

An iterator represents a stateful traversal. On each successful **next()** call, the iterator returns the next element and advances its state. When no elements remain, Java's contract requires **next()** to throw **NoSuchElementException**.

This rule clearly defines the boundary of traversal: the last element is still returned normally; the subsequent **next()** call is the operation that goes past the end of the traversal and must report an error. Iterator implementers must uphold that contract, while callers should check **hasNext()** before retrieving an element unless they intend to handle the end-of-iteration exception.

## The Contract of hasNext() and next()

The two core methods of **Iterator<E>** have distinct responsibilities:

- **hasNext()** returns **true** if the traversal has a next element. This method only checks state; it neither consumes an element nor moves the traversal position.
- **next()** returns the next element and advances the iterator's state. If the traversal has no elements left, the method must throw **java.util.NoSuchElementException**.

Example of an iterator traversing two elements **A** and **B**:

| Moment | hasNext() | Calling next() | State after call |
|---|---:|---|---|
| Before traversal | true | Returns A | Before B |
| After first element | true | Returns B | Reached the end |
| After last element | false | Throws NoSuchElementException | Remains exhausted |
| Calling again after exception | false | Continues throwing NoSuchElementException | Still exhausted |

The exception occurs on the call after the last element, not when retrieving the last element. If an iterator has a single element, the first **next()** call must return that element. Only the second call throws **NoSuchElementException**.

**NoSuchElementException** is an unchecked exception in the **java.util** package. The **Iterator.next()** method does not need to declare this exception in its signature. This is how the API signals that requesting the next element is no longer valid given the traversal's current state.

## Why Not Return null When Exhausted?

**null** can be a valid value stored in a collection. If an iterator used **null** as an end-of-iteration signal, the caller could not distinguish two cases: whether the next element is genuinely **null**, or whether the traversal has ended.

For example, a list with three elements **("Lan", null, "Minh")** still has three elements to traverse. The iterator must return **null** at the second position as a normal data value. Only after returning **"Minh"** must the next call throw **NoSuchElementException**, rather than returning **null**.

The exception convention gives the two situations distinct meanings:

- **null** is returned: the iterator retrieved an element, and that element's value is **null**.
- **NoSuchElementException** is thrown: the iterator has no elements left to return.

Therefore, do not use **null**, a default value such as **-1**, or a special string as an end marker if those values can also appear in the data.

## Using an Iterator Properly

The standard traversal pattern checks **hasNext()** before each **next()** call:

~~~java
Iterator<String> iterator = list.iterator();

while (iterator.hasNext()) {
    String element = iterator.next();
    process(element);
}
~~~

When **hasNext()** returns **false**, the loop terminates and does not call **next()** again. This is also why Java's **for-each** loop is convenient for collections implementing **Iterable**: the traversal mechanism automatically checks whether elements remain before retrieving the next one.

If calling **next()** directly without checking **hasNext()**, the caller must accept that the call may throw **NoSuchElementException**:

~~~java
Iterator<Integer> iterator = List.of(10).iterator();

int lastElement = iterator.next(); // Valid, receives 10
int nonexistent = iterator.next(); // Throws NoSuchElementException
~~~

In ordinary business code, do not use **try/catch** to replace checking **hasNext()** for every element. Here, the exception is the contract protecting the iterator against an out-of-bounds call; **hasNext()** is the normal way to ask whether traversal can continue.

## Implementing next() in a Custom Iterator

When implementing **Iterator<E>** yourself, check the remaining-element condition before reading and advancing the position. If exhausted, throw **NoSuchElementException** right at the beginning of the method. Do not increment the index first and check afterward, because doing so can push iterator state out of bounds and raise the wrong exception type such as **ArrayIndexOutOfBoundsException**.

The following example creates an **Iterable** object storing elements in an array. Each call to **iterator()** creates a new iterator with its own position:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public class IteratorExample {
    static final class NumberSequence<T> implements Iterable<T> {
        private final T[] elements;

        @SafeVarargs
        NumberSequence(T... elements) {
            this.elements = elements.clone();
        }

        @Override
        public Iterator<T> iterator() {
            return new Iterator<T>() {
                private int index;

                @Override
                public boolean hasNext() {
                    return index < elements.length;
                }

                @Override
                public T next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException(
                            "No more elements to iterate"
                        );
                    }

                    T result = elements[index];
                    index++;
                    return result;
                }
            };
        }
    }

    public static void main(String[] args) {
        NumberSequence<Integer> sequence = new NumberSequence<>(10, 20);
        Iterator<Integer> iterator = sequence.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

The condition **if (!hasNext())** guards the **next()** call when the array is empty or the position has reached the end. Only after confirming an element remains does the iterator read the value and increment **index**. Once the last element has been returned, **index** equals the array length; from that moment on, **hasNext()** always returns **false** and all subsequent **next()** calls properly throw **NoSuchElementException**.

Checking bounds before accessing the array also prevents storage details from leaking outside the contract. The caller receives a meaningful exception under the Iterator protocol rather than needing to know whether the iterator uses an array, linked list, or another structure.

## Testing the Exhausted Case

Tests should verify both when the exception occurs and the iterator's state after the exception. With JUnit 5, you can write:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IteratorExampleTest {
    @Test
    void nextOnEmptyIteratorThrowsNoSuchElementException() {
        Iterator<Integer> iterator =
            new IteratorExample.NumberSequence<Integer>().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextOnlyThrowsAfterReturningLastElement() {
        Iterator<Integer> iterator =
            new IteratorExample.NumberSequence<>(7).iterator();

        assertTrue(iterator.hasNext());
        assertEquals(7, iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedNextCallsAfterEndContinueThrowingProperException() {
        Iterator<Integer> iterator =
            new IteratorExample.NumberSequence<>(1).iterator();

        assertEquals(1, iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullIsAValidElementNotAnEndMarker() {
        Iterator<String> iterator =
            new IteratorExample.NumberSequence<String>((String) null).iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
~~~

The four tests above cover the critical boundaries:

1. An empty iterator must throw the exception on the very first **next()** call.
2. The last element must still be returned; the exception only occurs on the following call.
3. An exhausted iterator must keep reporting exhaustion, even if the caller invokes **next()** multiple times.
4. A **null** value is still returned if it is an actual element in the data.

In addition to these cases, you can verify that calling **hasNext()** consecutively does not consume elements. If **hasNext()** accidentally advances the position, the iterator may skip elements or report exhaustion too early.

## Distinguishing from Other Exceptions

Not every error during traversal is **NoSuchElementException**. Choosing the right exception type helps the caller understand the cause:

| Exception | Typical situation |
|---|---|
| **NoSuchElementException** | Calling **Iterator.next()** when the traversal has no remaining elements |
| **ConcurrentModificationException** | A fail-fast iterator detects that the collection was structurally modified outside supported mechanisms during traversal |
| **UnsupportedOperationException** | Calling an optional operation such as **Iterator.remove()** on an iterator that does not support it |
| **IllegalStateException** | Calling **remove()** when there is no corresponding valid **next()** call or that element has already been removed |
| **IndexOutOfBoundsException** | Accessing an invalid index via an index-based API such as **List.get(index)** |

In particular, **ConcurrentModificationException** is not a substitute for **NoSuchElementException**. The former relates to the policy for detecting collection modifications; the latter relates to the iterator having no elements left. An iterator can finish normally without any concurrent modification.

## Implementation Checklist

Before considering a custom iterator complete, verify:

- **hasNext()** returns **false** when the position reaches the end and does not modify the position.
- **next()** returns the current element and then advances the position exactly once.
- **next()** checks for exhaustion before accessing data.
- When out of elements, **next()** throws **java.util.NoSuchElementException**.
- Repeated **next()** calls after exhaustion still throw the same exception type; state does not wrap back to the beginning.
- **null** is returned as a value if it is a valid element.
- Tests cover empty iterators, single elements, past the last element, and repeated calls after exhaustion.

This contract gives every iterator in Java the same way to signal the end of traversal. Callers can rely on **hasNext()** for normal traversal, while **NoSuchElementException** guards the boundary when **next()** is called after the last element.
