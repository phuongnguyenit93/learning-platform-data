# Testing Multiple Iterators and Nested Loops

The Iterator pattern allows client code to traverse a set of elements without knowing the storage structure. In a simple operation, we often create just one iterator and call `hasNext()` and `next()` until data is exhausted. However, many algorithms need to traverse the same source multiple times: comparing pairs of elements, building a Cartesian product, finding duplicate pairs, or running an inner loop for each element of an outer loop.

Those scenarios require multiple independent cursors. Each iterator maintains its own traversal position, while the collection serves as data observed concurrently by the iterators. Tests need to verify two things: cursors do not accidentally consume each other's state, and nested loops execute the exact number of iterations per the chosen contract.

## 1. Distinguishing `Iterable` and `Iterator`

`Iterable<T>` represents a source from which code can request an iterator. `Iterator<T>` is a specific cursor carrying progress state over that source.

- Calling `iterator()` on a standard collection like `List` normally creates a new cursor starting from the beginning.
- Calling `next()` on one iterator advances only that cursor. Other iterators do not advance along with it.
- Calling `hasNext()` only checks whether elements remain; calling it multiple times must not cause the cursor to skip elements.
- When an iterator is out of elements, `next()` must throw `NoSuchElementException`.

Example of two iterators on the same list:

```java
List<String> names = List.of("An", "Bình", "Chi");
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
```

`first` has moved to the second element, while `second` still starts at the first element. The two iterators share the data source yet keep independent positions. This is the required property when an API promises to support multiple independent traversals.

Do not confuse creating multiple iterators with creating multiple data copies. With `ArrayList`, independent iterators still traverse the same backing list. If the list is structurally modified during traversal, iterators may detect the change and throw `ConcurrentModificationException`. Fail-fast is neither a snapshot nor a synchronization guarantee.

## 2. Each `iterator()` Call Must Create a Cursor Per the API Contract

When implementing `Iterable<T>` yourself, place traversal state inside the created iterator object instead of storing a shared cursor on the source object itself. If the API is designed to allow repeated or nested traversal, each call to `iterator()` must return a fresh cursor.

Example of an integer source over the half-open interval `[start, end)`:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRange implements Iterable<Integer> {
    private final int start;
    private final int end;

    public IntRange(int start, int end) {
        if (end < start) {
            throw new IllegalArgumentException("end must be >= start");
        }
        this.start = start;
        this.end = end;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = start;

            @Override
            public boolean hasNext() {
                return current < end;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current++;
            }
        };
    }
}
```

The `current` variable belongs to each anonymous iterator instance. Every call to `iterator()` creates a new `current` variable, so traversals do not share a cursor. If `current` were placed as a field on `IntRange`, the first traversal could cause the second traversal to start in the middle or at the end of the source.

Some data sources are intentionally designed as read-once, such as a data stream from a socket or an iterator wrapping a consumable result. For such an API, clearly advertise its single-use nature and do not promise support for repeated traversal. When an API is documented as a multi-traversal `Iterable`, test that contract directly.

## 3. Testing Two Iterators Advancing Independently

With JUnit 5, you can test both that each iterator starts at the beginning of the source and that advancing one iterator does not affect the other:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntRangeTest {
    @Test
    void eachIteratorHasAnIndependentCursor() {
        IntRange range = new IntRange(1, 4);
        Iterator<Integer> first = range.iterator();
        Iterator<Integer> second = range.iterator();

        assertEquals(Integer.valueOf(1), first.next());
        assertEquals(Integer.valueOf(1), second.next());
        assertEquals(Integer.valueOf(2), first.next());
        assertEquals(Integer.valueOf(2), second.next());
        assertEquals(Integer.valueOf(3), first.next());
        assertEquals(Integer.valueOf(3), second.next());

        assertFalse(first.hasNext());
        assertFalse(second.hasNext());
    }
}
```

If an implementation accidentally shares a cursor, the second assertion typically receives `2` instead of `1`. Interleaving calls across two iterators exposes shared-state bugs more clearly than exhausting the first iterator before traversing the second.

You can test the repeatability contract by calling `iterator()` after the first iterator is exhausted:

The snippet below shows a test method and helper added inside the `IntRangeTest` class above (placed before the closing `}` of the class):

```java
@Test
void aNewIteratorStartsAtTheBeginningAfterPreviousTraversal() {
    IntRange range = new IntRange(5, 7);

    assertEquals(List.of(5, 6), collect(range.iterator()));
    assertEquals(List.of(5, 6), collect(range.iterator()));
}

private static <T> List<T> collect(Iterator<T> iterator) {
    List<T> result = new ArrayList<>();
    while (iterator.hasNext()) {
        result.add(iterator.next());
    }
    return result;
}
```

Checking two consecutive traversals confirms the source can be traversed repeatedly; the interleaved test above confirms cursors coexist without consuming each other.

## 4. Nested `for-each` Loops Over the Same `Iterable`

A `for-each` loop on an `Iterable` calls `iterator()` to obtain a cursor for that loop. Therefore, when both loops receive an `Iterable` capable of producing independent iterators, the inner loop can start a fresh traversal for each element of the outer loop.

```java
List<Integer> values = List.of(1, 2, 3);
List<String> pairs = new ArrayList<>();

for (int left : values) {
    for (int right : values) {
        pairs.add(left + ":" + right);
    }
}

System.out.println(pairs);
// [1:1, 1:2, 1:3, 2:1, 2:2, 2:3, 3:1, 3:2, 3:3]
```

With `n` elements, the two loops above produce `n × n` pairs. With two sources of `m` and `n` elements respectively, the number of pairs is `m × n`. This is an ordered Cartesian product following the traversal order of the two sources. If a source is a collection that does not guarantee order such as `HashSet`, do not assert a specific output order in tests.

You can check the result using JUnit:

```java
@Test
void nestedForEachVisitsEveryOrderedPair() {
    List<Integer> values = List.of(1, 2, 3);
    List<String> actual = new ArrayList<>();

    for (int left : values) {
        for (int right : values) {
            actual.add(left + ":" + right);
        }
    }

    assertEquals(
        List.of("1:1", "1:2", "1:3",
                "2:1", "2:2", "2:3",
                "3:1", "3:2", "3:3"),
        actual
    );
}
```

This test verifies count, content, and pair order. Checking only `actual.size() == 9` could miss a bug that builds wrong pairs while still producing nine elements.

## 5. Nested Loops When Controlling `Iterator` Manually

When using `Iterator` directly, create the inner iterator on each pass of the outer loop. The following example recreates the `inner` cursor for each `outer` value:

```java
List<Integer> values = List.of(1, 2, 3);
List<String> pairs = new ArrayList<>();

Iterator<Integer> outer = values.iterator();
while (outer.hasNext()) {
    int left = outer.next();
    Iterator<Integer> inner = values.iterator();

    while (inner.hasNext()) {
        int right = inner.next();
        pairs.add(left + ":" + right);
    }
}
```

A common mistake is creating `inner` once before the outer loop and reusing it:

```java
Iterator<Integer> outer = values.iterator();
Iterator<Integer> inner = values.iterator(); // Wrong initialization placement

while (outer.hasNext()) {
    int left = outer.next();
    while (inner.hasNext()) {
        int right = inner.next();
        // Process pair left and right
    }
}
```

After the first outer iteration, `inner` is exhausted. Subsequent iterations have no inner elements to pair, causing missing data in the output. The fix is to create the inner iterator directly inside the outer loop, or use `for-each` over `Iterable` if manual cursor control is unnecessary.

A more serious mistake is using the exact same iterator for both loops:

```java
Iterator<Integer> shared = values.iterator();
while (shared.hasNext()) {
    int left = shared.next();
    while (shared.hasNext()) {
        int right = shared.next();
        // Both loops are consuming the same cursor
    }
}
```

The inner loop consumes the entire remainder of the cursor that the outer loop needs. The output is no longer a Cartesian product. Treat an iterator as a one-way forward stream; to start a new traversal, request a new cursor from a repeatable source.

## 6. Testing Edge Cases of Nested Loops

Edge cases often reveal misplaced cursor initialization, wrong loop termination conditions, or faulty assumptions about data:

| Case | What to verify |
| --- | --- |
| Empty outer source | Inner loop must not execute; result is empty. |
| Empty inner source | Each outer iteration runs but produces no pairs. |
| Both sources have one element | Produces exactly one pair. |
| Duplicate elements | Pair count still follows element positions, unless domain logic requires deduplication. |
| Two sources of different sizes | Pair count equals the product of their sizes. |
| Exhausted iterator | Do not call `next()` again; if called, must receive `NoSuchElementException`. |
| Calling `hasNext()` multiple times | Does not lose the next element. |

Example testing empty and single-element sources:

```java
@Test
void emptyOuterSourceProducesNoPairs() {
    List<Integer> outer = List.of();
    List<Integer> inner = List.of(10, 20);
    List<String> pairs = cartesianProduct(outer, inner);

    assertTrue(pairs.isEmpty());
}

@Test
void emptyInnerSourceProducesNoPairs() {
    List<Integer> outer = List.of(1, 2);
    List<Integer> inner = List.of();

    assertTrue(cartesianProduct(outer, inner).isEmpty());
}

@Test
void singletonSourcesProduceOnePair() {
    assertEquals(
        List.of("7:9"),
        cartesianProduct(List.of(7), List.of(9))
    );
}

private static List<String> cartesianProduct(
        Iterable<Integer> leftValues,
        Iterable<Integer> rightValues) {
    List<String> result = new ArrayList<>();
    for (int left : leftValues) {
        for (int right : rightValues) {
            result.add(left + ":" + right);
        }
    }
    return result;
}
```

Two sources with different sizes also need testing to avoid accidentally assuming they have equal element counts:

```java
@Test
void sourcesWithDifferentSizesProduceProductOfTheirSizes() {
    List<Integer> left = List.of(10, 20);
    List<Integer> right = List.of(1, 2, 3, 4);

    assertEquals(8, cartesianProduct(left, right).size());
}
```

In the final example, the two sources have two and four elements respectively, so the output has eight pairs. This test confirms the inner loop traverses the entire second source on every pass of the outer loop.

If the data contains duplicates, decide clearly whether the problem operates by position or by value. For list `[A, A]`, the Cartesian product has four positional pairs: `(A,A)` appears four times. If the business requirement is a set of unique value pairs, add a deduplication step and write dedicated assertions for that rule.

## 7. Checking State After an Iterator Is Exhausted

In nested loops, the inner cursor is created multiple times and can finish at different points. Verify exhaustion state rather than assuming every cursor still has elements:

```java
@Test
void exhaustedIteratorReportsNoNextElement() {
    Iterator<Integer> iterator = List.of(42).iterator();

    assertTrue(iterator.hasNext());
    assertTrue(iterator.hasNext());
    assertEquals(Integer.valueOf(42), iterator.next());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

Repeatedly testing `hasNext()` catches an iterator that advances its position inside the check method. By contract, checking whether elements remain must not consume the element; `next()` returns it and advances the cursor.

Do not call `next()` simply because the outer loop still has elements. Each loop condition must check its corresponding iterator:

```java
while (outer.hasNext()) {
    Integer left = outer.next();
    Iterator<Integer> inner = values.iterator();

    while (inner.hasNext()) {
        Integer right = inner.next();
        process(left, right);
    }
}
```

Mistakenly using `outer.hasNext()` in the inner loop condition can result in calling `inner.next()` after `inner` is exhausted, or skipping elements if the two sources have different sizes.

## 8. Do Not Confuse Multiple Iterators with Multiple Threads

Multiple independent iterators are often used sequentially within the same thread, such as in nested loops. This differs from multiple threads concurrently accessing a collection or calling methods on a single iterator.

- Two separate iterators on a list do not make the list thread-safe.
- An iterator has its own cursor state; do not share the same iterator across threads without an explicit synchronization design.
- If another thread structurally modifies the list during traversal, a fail-fast iterator may throw `ConcurrentModificationException`; do not rely on this exception as a synchronization mechanism.
- If an API uses a snapshot or concurrent collection, test according to the consistency policy published by that implementation.

When testing nested loops, do not spawn threads merely to prove two cursors are independent. Drive interleaved `next()` calls deterministically as shown in Section 3. Multi-threaded testing is a separate category requiring proper synchronization and observability criteria.

## 9. Checklist When Writing Tests

Before finalizing a test class for an `Iterable` or custom iterator, review:

1. Does calling `iterator()` twice create two cursors per the API contract?
2. Does advancing one cursor advance the other cursor?
3. After one traversal finishes, does a new traversal start at the published position?
4. Is the inner loop reinitialized for each element of the outer loop?
5. Does the output count equal the product of both source sizes when the problem calls for a Cartesian product?
6. Do assertions verify both content and order when order is guaranteed?
7. Are empty, singleton, duplicate, and differing-size cases tested?
8. Do repeated `hasNext()` calls preserve the next element, and does `next()` after exhaustion throw the right exception?
9. Do tests distinguish independent cursors from snapshots and thread safety?

Testing multiple iterators and nested loops uncovers bugs hard to spot in a single traversal: shared cursor state, un-reinitialized inner iterators, loop termination conditions referencing the wrong cursor, or incorrect output pair counts. When each iterator keeps separate state and repeatability contracts are verified, client code can combine traversals without knowing how the collection organizes data internally.
