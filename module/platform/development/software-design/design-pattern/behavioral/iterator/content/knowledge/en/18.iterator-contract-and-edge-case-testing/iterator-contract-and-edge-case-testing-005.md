# Testing Direct `next()` Calls and Calling `next()` After Exhaustion

An iterator is commonly used via a `while (iterator.hasNext())` loop, yet calling code can also invoke `next()` directly. Therefore, tests that only run a `while` loop are not enough to confirm the `Iterator` contract. We need to test the empty-iterator case, calling `next()` while elements remain, and calling `next()` after the last element has already been returned.

In Java, `Iterator<E>` describes how to sequentially access elements without requiring client code to know the internal storage structure. The contract of `next()` is clear: return the next element if one remains; otherwise, throw `NoSuchElementException`. An iterator must not use `null` to signal exhaustion, because `null` can also be a valid element in a collection.

## 1. Distinguishing `hasNext()` and `next()`

- `hasNext()` returns `true` if the iterator has a next element, and `false` when exhausted. This method helps calling code decide whether to continue traversing.
- `next()` retrieves and returns the next element, while advancing the traversal position to the following element. If no elements remain, the method must throw `NoSuchElementException`.

The two methods have different responsibilities. `hasNext()` checks the ability to continue; `next()` actually retrieves the element. Calling `hasNext()` multiple times consecutively must not lose elements or cause the iterator to advance. Conversely, calling `next()` directly is valid: calling code is not required to call `hasNext()` immediately before each `next()` call.

Example of common usage:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Example of direct calls:

```java
Iterator<String> iterator = names.iterator();
String first = iterator.next();
String second = iterator.next();
```

The second snippet is only safe if it is known beforehand that the iterator has at least two elements. If unsure, check `hasNext()` or handle `NoSuchElementException` according to the contract of the API you are building.

## 2. Required Behavior When the Iterator Is Exhausted

Suppose an iterator contains two elements `"An"` and `"Bình"`:

| Call | Expected result | State after call |
| --- | --- | --- |
| First `next()` | Returns `"An"` | `"Bình"` remaining |
| Second `next()` | Returns `"Bình"` | Exhausted |
| `hasNext()` | `false` | Still exhausted |
| Next `next()` | Throws `NoSuchElementException` | Still exhausted |
| Calling `next()` yet again | Continues throwing `NoSuchElementException` | Still exhausted |

The key point to verify is that `next()` must throw the exact exception type when no elements remain, rather than returning `null`, returning the last element again, or throwing an inappropriate exception such as `IndexOutOfBoundsException` from an unchecked internal list access.

With an empty iterator, the very first `next()` call must also throw `NoSuchElementException`. This is an important edge case because it catches implementations that only check state after having returned at least one element.

## 3. Example Implementation of a Simple Iterator

The following class creates a read-only iterator over a copy of the input list. The `cursor` variable stores the position of the next element to return:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class ListBackedIterator<T> implements Iterator<T> {
    private final List<T> elements;
    private int cursor;

    ListBackedIterator(List<T> elements) {
        this.elements = new ArrayList<>(elements);
        this.cursor = 0;
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Iterator is exhausted");
        }

        return elements.get(cursor++);
    }
}
```

`next()` checks state before accessing the list. When elements remain, `elements.get(cursor++)` retrieves the current element and increments `cursor`. When `cursor` equals the list size, the method throws `NoSuchElementException` and does not alter `cursor`. Consequently, all subsequent `next()` calls receive the same exception type.

This example uses an internal `ArrayList` to focus on illustrating the iterator contract; an iterator implementation over a linked structure can retrieve the next element by advancing a node reference. Regardless of storage structure, the behavior observed through `Iterator` must still obey the contract above. The sample class does not override `remove()`, so removal is unsupported per the default implementation of `Iterator`.

## 4. Writing Tests for Direct `next()` Calls

With JUnit 5, `assertThrows` verifies that a call throws the expected exception. The following test calls `next()` without calling `hasNext()` beforehand:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class ListBackedIteratorDirectNextTest {
    @Test
    void nextReturnsElementsInOrderWithoutCallingHasNextFirst() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList("An", "Bình")
        );

        assertEquals("An", iterator.next());
        assertEquals("Bình", iterator.next());
    }
}
```

This test confirms that `next()` handles retrieving the next element on its own and does not depend on an immediate preceding `hasNext()` call. Both results must also be in the right order without duplication.

Next, check an empty iterator. This is a direct test for the initial exhaustion condition:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class EmptyIteratorTest {
    @Test
    void nextOnEmptyIteratorThrowsNoSuchElementException() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Collections.emptyList()
        );

        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

There is no need to call `hasNext()` before `assertThrows`. If a test calls `hasNext()` and then `next()`, it still checks the exception, but it does not prove `next()` works properly when called directly.

## 5. Testing `next()` After the Last Element

This case differs from an empty iterator: the iterator has successfully returned at least one element before reaching exhaustion. Verify that the next call throws the exception and the iterator remains in the exhausted state after the exception:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ExhaustedIteratorTest {
    @Test
    void nextAfterLastElementThrowsAndIteratorRemainsExhausted() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList("An")
        );

        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());

        assertThrows(NoSuchElementException.class, iterator::next);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

The first `next()` call returns the last element. Subsequent calls must all throw `NoSuchElementException`; the iterator must not return the last element again, return `null`, or reset its traversal position. Repeated checks catch bugs in `cursor` updates or post-exception state handling.

## 6. Checking That `hasNext()` Does Not Alter Traversal Position

Another bug is implementing `hasNext()` by prefetching an element or incrementing the cursor. In that case, calling `hasNext()` twice can skip an element. The following test confirms consecutive checks do not consume an element:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class HasNextTest {
    @Test
    void repeatedHasNextCallsDoNotConsumeTheNextElement() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList("An", "Bình")
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
    }
}
```

## 7. Do Not Use `null` to Signal Exhaustion

An iterator can traverse a collection containing `null`. Thus, `next()` returning `null` does not mean elements are exhausted. Only `hasNext()` and `NoSuchElementException` express the respective states of the contract.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class NullElementTest {
    @Test
    void nextCanReturnNullWhenNullIsAnActualElement() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList(null, "Bình")
        );

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("Bình", iterator.next());
    }
}
```

If an implementation uses `null` as an end-of-elements marker, it will fail to distinguish a valid `null` element from the finished state. This test catches that incorrect implementation. If a specific collection or API forbids `null`, document that constraint explicitly in its own contract; do not infer this restriction from `Iterator`.

## 8. List of Recommended Test Cases

| Case | What to verify |
| --- | --- |
| Empty iterator, immediate `next()` | Throws `NoSuchElementException` |
| Single-element iterator, `next()` | Returns the exact element |
| Multi-element iterator, consecutive `next()` calls | Returns all elements, in right order, without duplication or omission |
| Calling `hasNext()` multiple times before `next()` | Does not consume or skip elements |
| Calling `next()` immediately after the last element | Throws `NoSuchElementException` |
| Calling `next()` multiple times after exhaustion | Every call throws `NoSuchElementException` |
| Actual element is `null` and collection allows it | `next()` returns `null`, iterator continues if elements remain |

In tests, call `next()` directly in at least one case without checking `hasNext()` beforehand. If all tests only traverse using `while (hasNext())`, bugs in the exhausted branch of `next()` can remain hidden because client code never reaches that branch.

## 9. Common Mistakes When Testing Iterators

- **Returning `null` when exhausted:** violates the `Iterator.next()` contract and creates ambiguity when valid elements have value `null`.
- **Returning the last element multiple times:** the cursor was not updated or the exhaustion branch was not checked properly.
- **Throwing `IndexOutOfBoundsException`:** usually indicates the implementation let internal list access fail instead of checking and throwing `NoSuchElementException` per the contract.
- **Testing only through `while (hasNext())`:** fails to test direct calls when the iterator is empty or exhausted.
- **Letting `hasNext()` mutate the cursor:** can lose elements when calling code checks multiple times.
- **Calling `next()` only after checking `hasNext()` in every test:** misses the exact code path of `next()` that needs testing when no elements remain.

The iterator contract is the behavior every implementation must provide to client code. When writing tests, focus on what the caller observes: return values, order, remaining-element state, and exception type upon completion. Consequently, the same test suite can be applied to an array-based iterator, a linked-list iterator, or another data source.

## Key Takeaways

- `next()` can be called directly without calling `hasNext()` immediately beforehand.
- When no elements remain, `next()` must throw `NoSuchElementException`, including when the iterator is empty from the start.
- After exhaustion, calling `next()` again must still throw `NoSuchElementException`.
- `hasNext()` checks the ability to continue and does not consume elements.
- `null` can be a valid element; do not use it as a signal that the iterator has ended.
- Testing both results and boundary behavior verifies the contract regardless of the internal storage structure.
