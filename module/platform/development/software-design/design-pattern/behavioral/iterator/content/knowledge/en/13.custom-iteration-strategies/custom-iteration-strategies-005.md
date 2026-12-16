# Repeating hasNext() and Caching Filtered Results with Proper State

## Lesson Objectives

A filtering iterator returns only elements that satisfy a condition. To answer **hasNext()**, it may need to read multiple elements from the source iterator until it finds a matching element. If every **hasNext()** call rescans the source from scratch or re-evaluates an already-found element, the iterator may consume data incorrectly, repeat side effects, or drop results.

The proper design is to buffer one matching element and represent the buffer state explicitly. Once the buffer is ready, subsequent calls to **hasNext()** answer based on that state alone. Only **next()** consumes the element in the buffer and transitions the iterator back to searching for the next element.

In the Iterator module, the Iterator pattern enables client code to traverse elements sequentially without knowing the internal storage structure. This lesson focuses on building a custom filtering traversal strategy where repeated **hasNext()** calls never lose results and buffer state stays synchronized with **next()**.

After this lesson, you will be able to:

- Explain why a filtering iterator requires a look-ahead buffer.
- Design states to distinguish unprepared, buffered result ready, and source exhausted.
- Implement **hasNext()** so it can be called repeatedly without re-reading or re-evaluating a stored result.
- Implement **next()** to consume exactly one result and reset the buffer state.
- Handle **null** elements without confusing `null` with an empty buffer.
- Test predicate evaluation counts, element ordering, empty sources, and exhaustion behavior.
- Understand costs, limitations, and behavior when the predicate or source iterator throws an exception.

Examples use Java 11 or higher. Tests use JUnit 5.

## 1. The Filtering Iterator Problem

Suppose the source has the numbers:

~~~text
1, 2, 3, 4, 5, 6
~~~

The filtering iterator returns only even numbers. When the caller asks **hasNext()**, the iterator must locate the next matching element. It may read 1 and then 2 from the source to determine that 2 is the next result.

If the iterator does not retain 2, the next **next()** call will continue reading from 3 and lose 2. If each **hasNext()** call searches without saving the result, the iterator can advance through additional elements, evaluate the predicate repeatedly, or give inconsistent answers.

Desired behavior from caller code:

~~~java
Iterator<Integer> even = new FilteringIterator<>(
        List.of(1, 2, 3, 4, 5, 6).iterator(),
        value -> value % 2 == 0
);

if (even.hasNext()) {
    // A result is waiting; it has not been consumed yet.
}

if (even.hasNext()) {
    // Still the same waiting result.
}

System.out.println(even.next()); // 2
System.out.println(even.next()); // 4
System.out.println(even.next()); // 6
~~~

Both initial checks report that an element remains. Both refer to the value 2. Only when **next()** is invoked is 2 returned to the caller of the filtering iterator.

This is the key distinction between the source iterator and the filtering iterator:

- The source iterator may have already advanced past 1 and 2 while searching for a match.
- The filtering iterator has saved 2 in its buffer, so to the caller of the filtering iterator, 2 is still the unconsumed next element.

## 2. Three States to Distinguish

A clean filtering iterator can use three states:

| State | Meaning | Behavior of hasNext() |
|---|---|---|
| **NEEDS_PREPARATION** | Next matching element not yet sought | Scan source and update state |
| **READY** | One matching element is in the buffer | Return `true` without reading more from source |
| **DONE** | Source exhausted, no matching results left | Return `false` without reading more from source |

State transition diagram:

~~~text
                  matching element found
 NEEDS_PREPARATION ------------------------> READY
        |                                      |
        | source exhausted                     | next()
        v                                      |
       DONE <----------------------------------+
        ^
        |
        +--------- no more results ------------

READY -- hasNext() --> READY
DONE  -- hasNext() --> DONE
~~~

Both **READY** and **DONE** are resolved outcomes. Therefore, calling **hasNext()** repeatedly in either state does not need to repeat scanning the source.

After **next()** retrieves the buffered element, the iterator returns to **NEEDS_PREPARATION**. The next check will search for the following matching element.

Do not collapse these three states into a single **nextValue** variable and use **nextValue == null** to check whether the buffer holds data. If the source allows `null` elements, `null` can be a valid match. Buffer state must be represented separately from the stored value.

## 3. Implementing FilteringIterator

The following example implements a filtering iterator using a single look-ahead element. The class takes a source iterator and a predicate; it does not need to know whether the source is an `ArrayList`, a `LinkedList`, or another structure.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<E> implements Iterator<E> {

    private enum State {
        NEEDS_PREPARATION,
        READY,
        DONE
    }

    private final Iterator<? extends E> source;
    private final Predicate<? super E> predicate;

    private State state = State.NEEDS_PREPARATION;
    private E nextElement;

    public FilteringIterator(
            Iterator<? extends E> source,
            Predicate<? super E> predicate) {

        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (state != State.NEEDS_PREPARATION) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextElement = candidate;
                state = State.READY;
                return;
            }
        }

        nextElement = null;
        state = State.DONE;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return state == State.READY;
    }

    @Override
    public E next() {
        prepareNext();

        if (state != State.READY) {
            throw new NoSuchElementException(
                    "No more elements satisfy the condition"
            );
        }

        E result = nextElement;
        nextElement = null;
        state = State.NEEDS_PREPARATION;

        return result;
    }
}
~~~

The class stores at most one matching element at a time. Non-matching source elements are skipped; a matching element is held until **next()** returns it to the caller.

The **remove()** method is not overridden. By default in Java's `Iterator`, this operation throws **UnsupportedOperationException**. Supporting removal through a filtering iterator requires a dedicated design to identify which element in the source may be removed and coordinate source state with the buffer. Do not add `remove` casually.

## 4. Analyzing prepareNext()

The **prepareNext()** method transitions the iterator from the unprepared state into one of the two known states:

~~~java
private void prepareNext() {
    if (state != State.NEEDS_PREPARATION) {
        return;
    }

    while (source.hasNext()) {
        E candidate = source.next();

        if (predicate.test(candidate)) {
            nextElement = candidate;
            state = State.READY;
            return;
        }
    }

    nextElement = null;
    state = State.DONE;
}
~~~

The first check is the decision point:

~~~java
if (state != State.NEEDS_PREPARATION) {
    return;
}
~~~

If the buffer already holds an element (**READY**) or the source is exhausted (**DONE**), the method exits immediately. Hence, calling **hasNext()** repeatedly does not advance the source iterator once a candidate has been found.

The loop reads the source only while in **NEEDS_PREPARATION**. Each candidate is read exactly once from the source and tested with the predicate. When a matching candidate is found:

1. Save the candidate into **nextElement**.
2. Transition state to **READY**.
3. Exit preparation immediately.

If the source finishes with no matching candidate, the state transitions to **DONE**. Subsequent checks do not need to ask the source again.

## 5. hasNext() Simply Reports the Prepared State

The **hasNext()** method is very concise:

~~~java
@Override
public boolean hasNext() {
    prepareNext();
    return state == State.READY;
}
~~~

It triggers preparation if needed, then answers based on the state. Once **READY**, further calls do not re-evaluate the predicate for the waiting element.

Example:

~~~java
List<Integer> source = List.of(1, 2, 3, 4, 5);
Iterator<Integer> even = new FilteringIterator<>(
        source.iterator(),
        value -> value % 2 == 0
);

System.out.println(even.hasNext()); // true
System.out.println(even.hasNext()); // true
System.out.println(even.hasNext()); // true
System.out.println(even.next());    // 2
~~~

All three checks refer to the same stored result 2. None of them loses 2.

Note that **hasNext()** on a filtering iterator can perform significant work: if many consecutive elements do not match, it must read and test them until a match is found or the source ends. Stability does not mean every call runs in O(1) time. Only repeated **hasNext()** calls once already **READY** or **DONE** run in O(1).

## 6. next() Consumes Exactly One Buffered Element

The **next()** method also calls **prepareNext()** to support callers that invoke `next` directly without calling `hasNext()` first:

~~~java
@Override
public E next() {
    prepareNext();

    if (state != State.READY) {
        throw new NoSuchElementException();
    }

    E result = nextElement;
    nextElement = null;
    state = State.NEEDS_PREPARATION;

    return result;
}
~~~

When the state is **READY**, the method performs four steps:

1. Retrieve the stored value.
2. Clear the buffer reference.
3. Transition back to **NEEDS_PREPARATION**.
4. Return the retrieved value.

Only a successful **next()** call consumes the waiting result. Afterward, the iterator can prepare the subsequent element.

If the state is **DONE**, **next()** throws **NoSuchElementException**. Calling **hasNext()** multiple times after source exhaustion does not change this behavior.

## 7. Why Separate State from Buffer Value?

Suppose the source allows `null` and the predicate accepts `null`:

~~~java
List<String> values = Arrays.asList("A", null, "B");
~~~

If you check **nextElement != null** to determine whether an element is waiting, the iterator cannot distinguish two cases:

- The buffer has no element yet.
- The buffer holds a valid element whose value is `null`.

A state enum solves this problem. When **state == READY**, the buffer holds an element, regardless of whether that element's value is `null`.

Example:

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> source = Arrays.asList("A", null, "B");

Iterator<String> selected = new FilteringIterator<>(
        source.iterator(),
        value -> value == null || value.equals("B")
);

System.out.println(selected.hasNext()); // true
System.out.println(selected.hasNext()); // true
System.out.println(selected.next());    // null
System.out.println(selected.next());    // B
System.out.println(selected.hasNext()); // false
~~~

The first **hasNext()** call reads `"A"` and then `null` from the source and stores `null` in the buffer. The second call sees **READY**, so it does not read `"B"`. The first **next()** returns `null` and resets state. The following **next()** searches for and returns `"B"`.

`ConcurrentHashMap` forbids `null` keys or values, whereas a filtering iterator is a general-purpose strategy. Thus, the buffer representation must still work properly with sources that may contain `null`.

## 8. Tracking Predicate Invocation Counts

A useful test is counting how many times the predicate executes. Once a matching element is stored, repeated **hasNext()** calls must not re-evaluate the predicate for that element.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger evaluations = new AtomicInteger();

Iterator<Integer> iterator = new FilteringIterator<>(
        List.of(1, 2, 3, 4).iterator(),
        value -> {
            evaluations.incrementAndGet();
            return value % 2 == 0;
        }
);

System.out.println(iterator.hasNext()); // true
System.out.println(evaluations.get());  // 2: checked 1 and 2

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true
System.out.println(evaluations.get());  // still 2

System.out.println(iterator.next());    // 2
System.out.println(evaluations.get());  // still 2
~~~

On the first **hasNext()** call, the iterator has to test 1 and 2 to find an even number. After finding 2, it stores the result and stops. Subsequent checks only inspect the **READY** state, so the counter does not increase.

When **next()** is called, element 2 is consumed, yet the predicate does not need to run again. Only the next **hasNext()** call resumes reading from the source at element 3.

This also prevents a predicate with side effects from firing repeatedly for the same candidate just because the caller checks multiple times. Even so, prefer pure predicates that do not depend on side effects, time, or continuously changing external state.

## 9. Handling Exceptions from the Predicate or Source Iterator

A filtering iterator cannot automatically recover from every error during preparation.

In the implementation above, the source iterator has already returned a candidate before the predicate is invoked. If the predicate throws an exception, that exception propagates to the caller. The candidate has already been consumed from the source iterator and is not stored in the buffer.

Example:

~~~java
Predicate<Integer> predicate = value -> {
    if (value == 3) {
        throw new IllegalArgumentException("Invalid value");
    }
    return value % 2 == 0;
};
~~~

If the iterator is searching for a match and encounters 3, **hasNext()** may propagate **IllegalArgumentException** outward. Do not assume calling **hasNext()** again will retry element 3; the source has already moved past it.

Likewise, if the source iterator throws **ConcurrentModificationException** or a runtime exception representing an I/O error from a custom iterator, the filtering iterator should not silently turn that exception into `false`. `false` means it was determined no matching results remain; an exception means checking did not complete normally.

If business logic requires retries, saving errors, or recovering candidates when a predicate fails, design an additional state such as **EVALUATION_FAILED** along with an explicit retry policy. Do not add default retries, as a predicate may have side effects and re-running it could execute those side effects a second time.

## 10. Common Incorrect Implementations

### Wrong Approach 1: Rescanning the source on every hasNext()

~~~java
@Override
public boolean hasNext() {
    while (source.hasNext()) {
        E value = source.next();
        if (predicate.test(value)) {
            return true;
        }
    }
    return false;
}
~~~

This code consumes the matching candidate directly inside **hasNext()** without storing it. When **next()** is called, the element is lost.

### Wrong Approach 2: Using only null to represent buffer state

~~~java
private E nextElement;

@Override
public boolean hasNext() {
    if (nextElement == null) {
        // Find next element...
    }
    return nextElement != null;
}
~~~

If `null` is a valid element, the buffer state becomes ambiguous. Use a separate flag or state enum.

### Wrong Approach 3: Re-evaluating the predicate for an already-found result

~~~java
@Override
public boolean hasNext() {
    return sourceHasMatchingElement();
}
~~~

If **sourceHasMatchingElement()** keeps reading the source or running the predicate on each call, repeated checks can consume data and duplicate side effects. Store the matching candidate and mark **READY**.

### Wrong Approach 4: Failing to reset state after next()

If **next()** returns the element without transitioning from **READY** back to **NEEDS_PREPARATION**, the next **hasNext()** call will report that the old element is still there. Callers may receive the same element multiple times.

### Wrong Approach 5: Setting DONE before confirming the source is exhausted

If the iterator marks **DONE** immediately after finding a single candidate, it will fail to search for more results once the buffered element is consumed. Only set **DONE** when scanning has confirmed no matching candidates remain.

## 11. Testing with JUnit 5

The test suite should verify result contents, predicate evaluation counts, and state transitions. Do not just check that **hasNext()** returns `true`; prove that repeated calls do not consume the located result.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class FilteringIteratorTest {

    @Test
    void repeatedHasNextKeepsTheSameBufferedElement() {
        AtomicInteger evaluations = new AtomicInteger();

        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 2, 3, 4).iterator(),
                value -> {
                    evaluations.incrementAndGet();
                    return value % 2 == 0;
                }
        );

        assertTrue(iterator.hasNext());
        assertEquals(2, evaluations.get());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(2, evaluations.get());

        assertEquals(2, iterator.next());
        assertEquals(2, evaluations.get());
    }

    @Test
    void nextCanPrepareWithoutPriorHasNext() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 3, 4, 6).iterator(),
                value -> value % 2 == 0
        );

        assertEquals(4, iterator.next());
        assertEquals(6, iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void repeatedFalseDoesNotScanAnExhaustedSourceAgain() {
        AtomicInteger evaluations = new AtomicInteger();

        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 3, 5).iterator(),
                value -> {
                    evaluations.incrementAndGet();
                    return value % 2 == 0;
                }
        );

        assertFalse(iterator.hasNext());
        assertEquals(3, evaluations.get());

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertEquals(3, evaluations.get());

        assertThrows(NoSuchElementException.class, iterator::next);
        assertEquals(3, evaluations.get());
    }

    @Test
    void emptySourceHasNoPredicateEvaluation() {
        AtomicInteger evaluations = new AtomicInteger();

        Iterator<Integer> iterator = new FilteringIterator<>(
                List.<Integer>of().iterator(),
                value -> {
                    evaluations.incrementAndGet();
                    return true;
                }
        );

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertEquals(0, evaluations.get());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullCanBeStoredAsAValidBufferedElement() {
        List<String> source = Arrays.asList("A", null, "B");

        Iterator<String> iterator = new FilteringIterator<>(
                source.iterator(),
                value -> value == null || value.equals("B")
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void everyMatchingElementIsReturnedOnceAndInSourceOrder() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(1, 2, 4, 5, 6, 7).iterator(),
                value -> value % 2 == 0
        );

        List<Integer> actual = new ArrayList<>();

        while (iterator.hasNext()) {
            assertTrue(iterator.hasNext());
            actual.add(iterator.next());
        }

        assertEquals(List.of(2, 4, 6), actual);
    }

    @Test
    void predicateExceptionIsPropagated() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                List.of(2, 3, 4).iterator(),
                value -> {
                    if (value == 3) {
                        throw new IllegalArgumentException("bad candidate");
                    }
                    return value % 2 == 0;
                }
        );

        assertEquals(2, iterator.next());
        assertThrows(
                IllegalArgumentException.class,
                iterator::hasNext
        );
    }
}
~~~

These tests confirm:

- Multiple **hasNext()** calls do not lose the stored candidate.
- The predicate is not re-evaluated for the candidate currently in the buffer.
- **next()** can prepare a result itself when **hasNext()** has not been called.
- Upon source exhaustion, the **DONE** state prevents rescanning.
- An empty source does not invoke the predicate.
- `null` can be a valid buffered element.
- Matching elements are returned in order and exactly once.
- Exceptions from the predicate propagate outward.

## 12. Complexity and Buffer Limitations

The filtering iterator holds at most one matching element, so auxiliary memory is **O(1)**.

If the source has `n` elements and the predicate checks each element once, the full traversal costs **O(n)**, excluding the predicate's own cost. However, the time for an individual **hasNext()** call is not constant:

- If the very next element matches, preparation checks only one element.
- If `k` non-matching elements must be skipped, that call performs `k + 1` checks.
- If no matching elements remain, the call may scan the entire remainder of the source.
- Once **READY** or **DONE**, repeated **hasNext()** calls run in O(1).

A single-element buffer fits a sequential iterator with a single consumer. If multiple elements need to be peeked ahead, use a queue or bounded buffer, and clearly define the consumption policy and memory limits.

The filtering iterator in the example is not thread-safe. Do not share a single instance across multiple threads calling **hasNext()** and **next()** concurrently. If multiple consumers need to iterate, create separate iterators from a repeatable source or design a dedicated synchronized work-distribution mechanism.

## 13. Checklist Before Finalizing a Filtering Iterator

1. Does the state distinguish unprepared, buffered result waiting, and exhausted?
2. When **READY**, does **hasNext()** return `true` without reading more from the source?
3. When **DONE**, does **hasNext()** return `false` without rescanning the source?
4. Does **next()** consume exactly one buffered element and reset the state?
5. Does **next()** throw **NoSuchElementException** when exhausted?
6. Is a `null` value distinguished from an empty buffer?
7. Is the predicate prevented from being evaluated repeatedly for an already-stored candidate?
8. If the predicate throws an exception, is the candidate consumption behavior clearly documented?
9. Can the source iterator throw its own exceptions when the collection is modified?
10. Do tests count predicate invocations and verify empty sources, all-rejected elements, `null`, and final outputs?

## Self-Assessment

1. Why does a filtering iterator need to buffer a matching element?
2. What do the three states **NEEDS_PREPARATION**, **READY**, and **DONE** represent?
3. When already in **READY**, may **hasNext()** read more from the source?
4. After **next()** retrieves the buffered element, which state must the iterator transition to?
5. Why shouldn't **nextElement == null** be used to represent an empty buffer?
6. If the source contains `null` and the predicate accepts `null`, what must the iterator do?
7. Why is it important to count predicate invocations in tests?
8. If the predicate throws an exception after the source has returned a candidate, what happens in this design?
9. Why can **hasNext()** on a filtering iterator take O(n) in a single call?
10. Why shouldn't a filtering iterator be shared across multiple threads operating concurrently?

**Answer Hints:** A filtering iterator must read ahead to find a match and keep that candidate for the next `next()` call. **NEEDS_PREPARATION** requires searching for a result, **READY** means an element is waiting, and **DONE** confirms no results remain. When **READY**, `hasNext()` only reads state. `next()` returns the buffered element and resets to **NEEDS_PREPARATION**. Separate state is needed because `null` can still be valid data. A predicate counter proves a waiting candidate is not re-evaluated on repeated `hasNext()` calls. If the predicate throws an exception, the exception propagates; the candidate already pulled from the source was not saved and is not automatically retried. A single `hasNext()` call may scan many non-matching elements. Sharing an iterator across threads causes contention over buffer state and source state.
