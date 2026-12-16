# Testing `forEachRemaining()` When Newly Created, Partially Traversed, and Exhausted

The Iterator pattern decouples element traversal from the storage structure. In Java, `Iterator<E>` provides `hasNext()` and `next()` for element-by-element operations; since Java 8, `forEachRemaining(Consumer<? super E> action)` allows processing all remaining elements with a single action. This method **consumes the remainder of the invoking iterator itself**. Therefore, test outcomes must depend on the iterator's current position prior to the call.

This lesson focuses on three common states: a newly created iterator, a partially traversed iterator, and an exhausted iterator. We also test an empty iterator, repeated calls, an action throwing an exception, a `null` argument, and how to write tests aligned with the API contract.

## 1. Contract of `forEachRemaining()`

Method signature:

```java
default void forEachRemaining(Consumer<? super E> action)
```

The method accepts a `Consumer` capable of handling type `E` or a supertype of `E`. If the call completes normally, the action is applied to each remaining element in the iterator's traversal order (when the collection has a defined order). Afterward, the iterator has consumed all remaining elements.

The default implementation is semantically equivalent to:

```java
default void forEachRemaining(Consumer<? super E> action) {
    Objects.requireNonNull(action);
    while (hasNext()) {
        action.accept(next());
    }
}
```

This is a behavioral description, not a requirement that every implementation execute this exact internal loop. An implementation may override the method for batch processing or to reduce method-call overhead. Tests should verify observable outcomes per the contract, without depending on the internal count of `hasNext()` or `next()` calls.

Several points to remember:

- `forEachRemaining` processes only the **remaining** elements from the current position; it does not rewind to the start of the collection.
- If it completes normally, the iterator is exhausted. Calling the method again invokes no further actions.
- If the iterator is already exhausted, the method performs no action.
- If `action` is `null`, the method must throw `NullPointerException`, even when the iterator has no remaining elements.
- If the action throws an exception, the exception is propagated to the caller and the call stops there. The contract does not guarantee identical post-exception recovery state of the iterator across all implementations.
- Do not assume a specific order if the iterator does not guarantee that order.

## 2. Three States Before Calling

Suppose an ordered source is `[10, 20, 30, 40]`. The iterator's state prior to the call determines which values the consumer receives.

| State before call | Operations already performed | Values the consumer should receive upon success |
|---|---|---|
| Newly created | `next()` not called | `[10, 20, 30, 40]` |
| Partially traversed | `next()` called twice | `[30, 40]` |
| Exhausted | `next()` called until the end | `[]` |
| Empty source | No elements | `[]` |

With a partially traversed iterator, elements returned earlier must not be received again by the consumer. With an exhausted iterator, the consumer is not invoked. These two cases are easily missed if only a newly created iterator is tested.

## 3. Preparing the JUnit Test Suite

The examples use JUnit 5 and standard Java collections:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class IteratorForEachRemainingTest {
    // Tests are presented in the following sections.
}
```

Using an ordered list verifies the exact order in which the consumer receives data. Each test creates a fresh iterator so one test's state does not affect another.

## 4. Newly Created Iterator: Processing All Elements

When an iterator has just been created, no elements have been consumed. `forEachRemaining` must pass all elements to the consumer in list order:

```java
@Test
void processesEveryElementWhenIteratorIsNew() {
    List<Integer> source = List.of(10, 20, 30, 40);
    Iterator<Integer> iterator = source.iterator();
    List<Integer> received = new ArrayList<>();

    iterator.forEachRemaining(received::add);

    assertEquals(List.of(10, 20, 30, 40), received);
    assertFalse(iterator.hasNext());
}
```

This test confirms three things: all elements are processed, order is preserved, and the iterator is exhausted after the call completes. If the implementation drops the first/last element or processes in the wrong order, list comparison catches the bug.

You should not check only the element count. Two results of the same size can still be out of order or contain a duplicate element and miss another.

## 5. Partially Traversed Iterator: Processing Only the Remaining Suffix

Calling `next()` before `forEachRemaining` changes the current position. The following example consumes the first two elements, then checks that the consumer receives only the last two elements:

```java
@Test
void processesOnlyRemainingElementsAfterPartialTraversal() {
    List<Integer> source = List.of(10, 20, 30, 40);
    Iterator<Integer> iterator = source.iterator();

    assertEquals(10, iterator.next());
    assertEquals(20, iterator.next());

    List<Integer> received = new ArrayList<>();
    iterator.forEachRemaining(received::add);

    assertEquals(List.of(30, 40), received);
    assertFalse(iterator.hasNext());
}
```

This is the most important test to distinguish `Iterator.forEachRemaining` from re-traversing a collection. The method neither creates a new iterator nor resets the cursor. It continues from the iterator object's current state.

You can add an independent check that the already-visited part does not appear again:

```java
@Test
void doesNotDeliverElementsAlreadyReturnedByNext() {
    Iterator<Integer> iterator = List.of(1, 2, 3).iterator();
    List<Integer> received = new ArrayList<>();

    int first = iterator.next();
    iterator.forEachRemaining(received::add);

    assertEquals(1, first);
    assertEquals(List.of(2, 3), received);
}
```

## 6. Exhausted Iterator: Consumer Is Not Invoked

An iterator that has already consumed all elements has nothing left to do. `forEachRemaining` must return normally without invoking the consumer:

```java
@Test
void doesNothingWhenIteratorIsAlreadyExhausted() {
    Iterator<Integer> iterator = List.of(7, 8).iterator();
    assertEquals(7, iterator.next());
    assertEquals(8, iterator.next());
    assertFalse(iterator.hasNext());

    AtomicInteger calls = new AtomicInteger();
    iterator.forEachRemaining(value -> calls.incrementAndGet());

    assertEquals(0, calls.get());
    assertFalse(iterator.hasNext());
}
```

It can be called multiple times to confirm the iterator stays exhausted and the consumer receives no further elements:

```java
@Test
void repeatedCallsAfterExhaustionDoNotInvokeConsumer() {
    Iterator<Integer> iterator = List.of(5).iterator();
    iterator.forEachRemaining(value -> {});

    AtomicInteger calls = new AtomicInteger();
    iterator.forEachRemaining(value -> calls.incrementAndGet());
    iterator.forEachRemaining(value -> calls.incrementAndGet());

    assertEquals(0, calls.get());
    assertFalse(iterator.hasNext());
}
```

Repeated calls after the iterator is exhausted do not rewind the iterator to the beginning. If the application needs to traverse again, request a new iterator from the original `Iterable` or collection.

## 7. Empty Source and Null Consumer

An empty source is a distinct edge case: a newly created iterator is already exhausted. A valid consumer must not be invoked:

```java
@Test
void emptyIteratorDoesNotInvokeConsumer() {
    Iterator<Integer> iterator = List.<Integer>of().iterator();
    AtomicInteger calls = new AtomicInteger();

    iterator.forEachRemaining(value -> calls.incrementAndGet());

    assertEquals(0, calls.get());
    assertFalse(iterator.hasNext());
}
```

A `null` argument must be rejected. Check both a non-empty iterator and an empty iterator to verify behavior does not depend on state:

```java
@Test
void nullActionIsRejectedEvenWhenIteratorIsEmpty() {
    Iterator<Integer> nonEmpty = List.of(1).iterator();
    Iterator<Integer> empty = List.<Integer>of().iterator();

    assertThrows(NullPointerException.class,
            () -> nonEmpty.forEachRemaining(null));
    assertThrows(NullPointerException.class,
            () -> empty.forEachRemaining(null));
}
```

This check also reminds API authors not to skip argument validation merely because there are no elements to process.

## 8. Consumer Throws an Exception

If the consumer throws an unchecked exception, that exception is propagated to the caller and the current call stops. Elements following the failing element are not processed within that call:

```java
@Test
void propagatesExceptionThrownByConsumer() {
    Iterator<Integer> iterator = List.of(1, 2, 3, 4).iterator();
    List<Integer> received = new ArrayList<>();
    IllegalStateException failure = new IllegalStateException("consumer failed");

    IllegalStateException thrown = assertThrows(
            IllegalStateException.class,
            () -> iterator.forEachRemaining(value -> {
                received.add(value);
                if (value == 2) {
                    throw failure;
                }
            })
    );

    assertSame(failure, thrown);
    assertEquals(List.of(1, 2), received);
}
```

You should not add a generic assertion that the iterator will definitely resume from the third element if `forEachRemaining` is called again. How implementations update internal state before, during, or after invoking the consumer can vary. The contract guarantees the exception is propagated; it does not provide a general recovery rule ensuring all implementations share the same iterator position after an exception. If the application relies on the recovery behavior of a specific iterator, test and document that implementation's behavior separately.

## 9. Checking `ListIterator` State After Consuming the Remainder

`ListIterator` adds `nextIndex()`, `previousIndex()`, and backward movement. After `forEachRemaining` completes normally, the cursor sits at the end of the list. You can verify this by moving backward to retrieve the last element:

```java
@Test
void listIteratorCanMoveBackwardAfterForEachRemaining() {
    ListIterator<Integer> iterator =
            new ArrayList<>(List.of(11, 22, 33)).listIterator();

    assertEquals(11, iterator.next());

    List<Integer> received = new ArrayList<>();
    iterator.forEachRemaining(received::add);

    assertEquals(List.of(22, 33), received);
    assertEquals(3, iterator.nextIndex());
    assertTrue(iterator.hasPrevious());
    assertEquals(33, iterator.previous());
}
```

This check is useful when the API provides both forward and backward traversal. It confirms the call moved the cursor to the end of the list, rather than running the consumer over a detached copy.

## 10. Modifying the Collection Inside the Consumer

Do not write a generic test assuming every iterator must safely handle the consumer modifying the source collection. The `Iterator.forEachRemaining` contract specifies that behavior is undefined if the action modifies the collection in any way, including calling `remove` or other mutating methods of the iterator itself, unless an overriding implementation specifies a concurrent-modification policy.

The following example should not be used as a portable expectation across implementations:

```java
// Do not use as a general expectation for all Iterators.
iterator.forEachRemaining(value -> source.add(value));
```

For a specific collection like `ArrayList`, implementations typically have a fail-fast mechanism and may throw `ConcurrentModificationException` when detecting structural modification. This is a best-effort bug-detection mechanism, not a synchronization guarantee or a guarantee that every modification is detected. If you need to test fail-fast behavior, write separate tests for the specific collection and do not generalize that outcome into a contract for every iterator.

If the goal is to remove elements during traversal, choose an update mechanism supported by the API, such as `Iterator.remove()` in an explicit control loop. If you need to traverse over a stable set while the source may change, consider a snapshot iterator or a concurrent collection with documented semantics.

## 11. Distinguishing `Iterator.forEachRemaining` from Other Traversal APIs

Similar method names can cause tests to target the wrong object:

- `iterator.forEachRemaining(action)` continues from the current position and consumes that iterator.
- `iterable.forEach(action)` traverses the `Iterable`'s elements; the default implementation creates/obtains an iterator from the iterable for that traversal. It does not continue an iterator previously partially traversed by the application.
- `stream.forEach(action)` is a terminal operation of the Stream API with its own execution rules.
- `spliterator.forEachRemaining(action)` belongs to the `Spliterator` contract, not `Iterator`.

Therefore, if you need to test an iterator on which `next()` was already called, invoke `forEachRemaining` directly on that exact iterator variable. Calling `source.forEach(...)` does not test the in-progress state of the held iterator.

## 12. Recommended Test Matrix

| Test case | Setup | Primary expectation |
|---|---|---|
| Newly created iterator | Multi-element list | Consumer receives all elements in order |
| Partially traversed | Call `next()` one or more times | Consumer receives only the remaining suffix |
| Exhausted | Consume completely with `next()` | Consumer is not invoked |
| Repeated calls after exhaustion | Call `forEachRemaining` multiple times | No new invocations occur |
| Empty source | Iterator of empty list | Completes normally, no callback |
| Null action | Pass `null` | Throws `NullPointerException` |
| Consumer throws error | Consumer throws exception at an element | Exception propagates; call stops |
| `ListIterator` | Consume remainder then call `previous()` | Cursor is at the end after normal completion |
| Modify collection in callback | Mutate source structure | Test only per specific implementation's policy |

A good test suite should check received values, order, callback count, and iterator state after normal completion. Avoid checking internal details such as the number of `hasNext()` calls, since implementations are allowed to override the method for optimization.

## 13. Checklist When Writing a Custom Iterator

When implementing `Iterator<E>`, ensure `forEachRemaining` inherits proper behavior from `hasNext()` and `next()`, or if overridden, still adheres to the same contract. You can use the following checklist during review:

1. Does a newly created iterator deliver all elements in order?
2. After several `next()` calls, does `forEachRemaining` start at the exact next element?
3. When the iterator is exhausted or the source is empty, is the consumer skipped?
4. Do repeated calls after exhaustion continue not invoking the consumer?
5. Is `action == null` rejected with `NullPointerException`?
6. Are exceptions from the consumer propagated rather than swallowed?
7. Do you avoid promising unspecified behavior when the callback modifies the collection?
8. If the implementation overrides the method, do tests verify public behavior rather than assumptions about implementation?

`forEachRemaining` is an operation that consumes the remaining state of an iterator. Testing all three states—newly created, partially traversed, and exhausted—helps catch common bugs involving cursors, repeated elements, skipped elements, and unexpected callbacks. Combining edge cases and exception checks helps keep iterators compliant with the Java contract and predictable in real loops.
