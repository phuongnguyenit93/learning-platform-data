# Bounding Element Counts and Terminating Unbounded Iteration Sources

An iterator does not necessarily have a natural endpoint. A source might generate the next number on demand, read a continuous stream of events, or compute values from an infinite formula. For such sources, `hasNext()` may always return `true`; a `while (iterator.hasNext())` or `for-each` loop will run forever unless the client imposes its own stopping condition.

When designing custom iteration strategies, it is essential to define who is responsible for terminating the traversal. You can bound by element count, stop when a predicate ceases to hold, stop at a deadline, or cancel via an external signal. Limiting the element count is simple and easy to test, though it does not bound execution time if fetching an element blocks.

## 1. Bounded, Unknown-Size, and Unbounded Sources

Three common source categories behave differently:

| Source Type | Characteristics | Examples | Termination Condition |
| --- | --- | --- | --- |
| Bounded | Maximum element count is known or finite | `ArrayList`, array, fully loaded query results | Iterator runs out of elements and `hasNext()` returns `false` |
| Unknown size | Can terminate, but remaining count is unknown upfront | Reading a file line by line, database cursor records, paginated API responses | Source signals end of data |
| Unbounded | Can continue producing or receiving elements indefinitely | Sequence of natural numbers, event ticks, continuous telemetry stream | Client must apply a count limit, predicate, timeout, or cancellation |

Unknown size does not mean infinite. A large file still has an end; the program simply does not know the line count before reading it. Conversely, an iterator generating natural numbers may never run out of elements.

Simple infinite source example:

```java
import java.math.BigInteger;
import java.util.Iterator;

Iterable<BigInteger> naturalNumbers = () -> new Iterator<BigInteger>() {
    private BigInteger current = BigInteger.ZERO;

    @Override
    public boolean hasNext() {
        return true;
    }

    @Override
    public BigInteger next() {
        BigInteger result = current;
        current = current.add(BigInteger.ONE);
        return result;
    }
};
```

`hasNext()` always returns `true`, so the iterator never signals exhaustion. Using `BigInteger` avoids signed integer overflow at `Long.MAX_VALUE`. If using `long`, you must define how reaching the numeric representation limit is handled.

## 2. Why Bound Traversal?

With an unbounded source, the following loop has no stopping condition:

```java
for (BigInteger number : naturalNumbers) {
    process(number);
}
```

The loop body continues running as long as the source generates data. That may be appropriate for a long-running event listener service, but not for a task that only needs a few samples, one page of results, or a bounded slice for a report.

An explicit bound helps:

- Guarantee a traversal consumes at most a fixed number of elements.
- Prevent infinite loops in tasks that must terminate.
- Control how much data enters memory or gets processed.
- Write deterministic tests for infinite sources.
- Separate data generation responsibility from data consumption policy.

An element count limit does not equate to an absolute resource bound. A single element may be huge; processing one element may be slow; the source may block indefinitely inside `hasNext()` or `next()`. Those limits must be designed separately.

## 3. Wrapping an Iterable with an Element Count Limit

You can create a new `Iterable<T>` that yields at most `maxElements` elements from a source. Each `iterator()` call on the wrapper asks the source for a new iterator, so re-iterability of the wrapper depends on the re-iterability of the source.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class Iterables {
    private Iterables() { }

    public static <T> Iterable<T> limit(
            Iterable<? extends T> source,
            long maxElements) {
        Objects.requireNonNull(source, "source");
        if (maxElements < 0) {
            throw new IllegalArgumentException("maxElements must be >= 0");
        }

        return () -> new Iterator<T>() {
            private final Iterator<? extends T> delegate = source.iterator();
            private long remaining = maxElements;

            @Override
            public boolean hasNext() {
                return remaining > 0 && delegate.hasNext();
            }

            @Override
            public T next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                T value = delegate.next();
                remaining--;
                return value;
            }
        };
    }
}
```

The wrapper maintains two pieces of state:

- `delegate` is the underlying iterator reading data from the original source.
- `remaining` is the number of elements the wrapper is still permitted to return.

`hasNext()` returns `true` only when quota remains and the source still has elements. `next()` checks that condition, successfully retrieves one element, and only then decrements `remaining`. When the source is exhausted or quota hits zero, `next()` throws `NoSuchElementException` per the `Iterator` contract.

The wrapper does not override `remove()`, inheriting `Iterator`'s default unsupported behavior. This is intentional: the wrapper governs only the read limit without claiming permission to mutate the source. If removal must be supported, explicitly design and test tracking the most recently returned element and delegating `remove()` to the delegate.

### Using It with an Infinite Source

```java
Iterable<BigInteger> firstTen = Iterables.limit(naturalNumbers, 10);

for (BigInteger number : firstTen) {
    System.out.println(number);
}
// 0 through 9, then the loop terminates.
```

The underlying source can still produce data indefinitely. The wrapper simply lets the current pass receive at most ten elements. It needs no knowledge of how the source generates the next element.

### Limit Boundary Cases

| `maxElements` | Behavior |
| ---: | --- |
| `0` | `hasNext()` returns `false`; `delegate.next()` is never called |
| `1` | At most one successful `next()` call |
| `n` greater than source length | Traverses the entire source and ends naturally |
| `n` equal to source length | Traverses all source elements and ends |
| Negative value | Throws `IllegalArgumentException` when creating the wrapper |

The limit is a maximum element count, not a mandatory element count. If the source contains only three elements and the quota is ten, the wrapper yields only three elements.

## 4. Distinguishing Source Limits from Result Limits

The order in which filtering and limiting are combined changes the meaning of the output. Suppose a source produces natural numbers and you want the first five even numbers.

Limiting after filtering:

```java
Stream.iterate(0, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .limit(5)
    .forEach(System.out::println);
// 0, 2, 4, 6, 8
```

Filtering first and limiting second: the stream keeps reading the source until it finds five elements satisfying the predicate.

Limiting before filtering:

```java
Stream.iterate(0, n -> n + 1)
    .limit(5)
    .filter(n -> n % 2 == 0)
    .forEach(System.out::println);
// 0, 2, 4
```

Here, only the first five elements of the source are examined, and then filtered. Thus, the output contains only three even numbers. Clarify whether the requirement means "take at most five elements from the source" or "find the first five matching elements."

If the predicate is never true, `filter(...).limit(5)` on an infinite source can still run forever because it never collects five matches. A limit placed after a filter does not bound how many source elements are read. If you also need to bound total reads, apply a quota to the source upfront, or combine source and result quotas as required.

## 5. Using Stream.limit() for Unbounded Sources

The Stream API provides `limit(long maxSize)`, a short-circuiting intermediate operation. On an infinite stream, `limit(n)` allows the pipeline to terminate after at most `n` elements pass through that point in the stream.

```java
import java.math.BigInteger;
import java.util.stream.Stream;

Stream.iterate(BigInteger.ZERO, n -> n.add(BigInteger.ONE))
    .limit(10)
    .forEach(System.out::println);
```

`limit()` has been available since Java 8. `maxSize` must be non-negative; negative values throw `IllegalArgumentException`. When `maxSize` is `0`, the stream needs to emit no elements.

`limit()` is an intermediate operation; the pipeline executes only when a terminal operation such as `forEach`, `toList`, `count`, or `collect` runs. Calling `stream.limit(10)` and discarding the return value consumes no data.

Not every terminal operation terminates on an infinite source. `forEach()` processes all elements emitted by the stream and imposes no limit of its own. `collect()` likewise usually consumes the entire stream. Combining with `limit()` or a short-circuiting terminal operation like `findFirst()` or `anyMatch()` establishes a termination condition.

## 6. Stopping on a Condition with takeWhile()

When a source can keep producing data and you only need the leading prefix matching a condition, use `takeWhile(predicate)`. Introduced in Java 9, this method takes consecutive elements from the start while the predicate remains `true`; as soon as the first non-matching element is encountered, the rest are not forwarded downstream.

```java
Stream.iterate(1, n -> n + 1)
    .takeWhile(n -> n <= 5)
    .forEach(System.out::println);
// 1, 2, 3, 4, 5
```

`takeWhile()` differs from `filter()`:

- `filter()` skips non-matching elements and continues searching for matching elements later on.
- `takeWhile()` ends the stream prefix at the very first element that fails the predicate.

Example:

```java
Stream.of(2, 4, 7, 8, 10)
    .takeWhile(n -> n % 2 == 0)
    .forEach(System.out::println);
// 2, 4

Stream.of(2, 4, 7, 8, 10)
    .filter(n -> n % 2 == 0)
    .forEach(System.out::println);
// 2, 4, 8, 10
```

`takeWhile()` fits ordered sources when the stopping rule means "until the first boundary is hit." On unordered streams, do not assume a stable prefix like a sequential list.

If the predicate is always true on an infinite source, `takeWhile()` will not terminate either. If the predicate is always false, the result is empty after testing the first element. Stopping predicates must therefore be evaluated alongside source characteristics.

## 7. Short-Circuit Terminal Operations

Several terminal operations can stop early once sufficient information is available:

| Terminal operation | Condition enabling early exit | Case that may never terminate on infinite sources |
| --- | --- | --- |
| `findFirst()` | First element is found | Source emits no elements or hangs while searching for an element |
| `findAny()` | Any element is found | Source emits no elements |
| `anyMatch(p)` | An element where `p` returns `true` is found | No element satisfies `p` |
| `allMatch(p)` | An element where `p` returns `false` is found | Every element satisfies `p` |
| `noneMatch(p)` | An element where `p` returns `true` is found | No element satisfies `p` |

Short-circuiting does not guarantee every infinite source terminates. For example, `Stream.iterate(1, n -> n + 1).anyMatch(n -> n == 5)` stops upon hitting `5`; however, searching for a value that never occurs produces no match to trigger early exit.

## 8. An Element Count Limit Is Not a Timeout

A wrapper with a quota of ten elements bounds only the number of successful returns. It does not guarantee completion within a fixed amount of wall-clock time. For instance, an iterator reading from a socket might block indefinitely inside `hasNext()` or `next()` waiting for data. Quota remains unused, yet the read call never returns.

If the requirement is a time bound, additional mechanisms are required:

- Deadlines based on `System.nanoTime()` checked between reads.
- Timeouts on the data source itself, such as socket timeouts or query execution timeouts.
- A cancellation token or cancellation flag checked between elements.
- Thread interruption when both the source and read API support interruption.

Checking a deadline before `next()` cannot unblock a stalled `next()` call. For true timeouts, the source must support timeouts or reads must run under a mechanism that can cancel and release resources safely.

Example combining an element limit and a deadline:

```java
long startedAt = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(2);
long maxElements = 100;
long processed = 0;

Iterator<Event> iterator = eventSource.iterator();
while (processed < maxElements
        && System.nanoTime() - startedAt < timeoutNanos
        && iterator.hasNext()) {
    process(iterator.next());
    processed++;
}
```

This snippet checks the deadline only between calls. If `hasNext()`, `next()`, or `process()` blocks for more than two seconds, the loop still has to wait for that operation. Source-level and processing-level timeouts must be configured separately.

## 9. Canceling Traversal and Releasing Resources

An iteration source may hold resources such as files, sockets, database cursors, or event subscriptions. `Iterator` has no standard `close()` method, so exiting a loop does not automatically release resources.

If a source has a lifecycle, model it with an explicit resource-management API such as `AutoCloseable`, or use an abstraction supporting cancellation. For a `Stream` backed by a file, close the stream:

```java
try (Stream<String> lines = Files.lines(path)) {
    lines.limit(100).forEach(System.out::println);
}
```

`try-with-resources` closes the stream and underlying file even when a terminal operation stops early or throws an exception. For continuous subscriptions, unsubscribe when quota is reached, the deadline expires, or the client requests cancellation.

An element count limit determines when the client stops reading. It does not replace closing the source. If a wrapper accepts a resource-backed source, explicitly specify ownership and closing responsibility to avoid premature closure or resource leaks.

## 10. Spliterator and Unknown-Size Sources

`Spliterator` provides `tryAdvance(action)` to consume one element, returning `true` if an element was processed and `false` when the source is exhausted. On an infinite source, `tryAdvance()` can keep returning `true` forever.

`estimateSize()` returns an estimate of remaining elements. If the exact size is known, the spliterator can report the `SIZED` characteristic; otherwise, the estimate may be `Long.MAX_VALUE`. That value alone does not prove the source is infinite; it simply means an exact size is unavailable.

```java
import java.math.BigInteger;
import java.util.Spliterator;

Spliterator<BigInteger> spliterator = naturalNumbers.spliterator();
long maxElements = 5;

for (long count = 0; count < maxElements; count++) {
    boolean advanced = spliterator.tryAdvance(System.out::println);
    if (!advanced) {
        break;
    }
}
```

Because the loop enforces an explicit quota, it terminates after at most five advances even on an unbounded source. If the source is bounded and runs out before the quota, `tryAdvance()` returns `false` and the loop exits early.

## 11. Testing the Limiting Wrapper

Tests should verify a zero quota, a quota smaller than the source, a quota larger than the source, an empty source, and an unbounded source. Example using `Iterables.limit` from above:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IterablesLimitTest {
    private static Iterable<BigInteger> naturals() {
        return () -> new Iterator<BigInteger>() {
            private BigInteger current = BigInteger.ZERO;

            @Override
            public boolean hasNext() {
                return true;
            }

            @Override
            public BigInteger next() {
                BigInteger result = current;
                current = current.add(BigInteger.ONE);
                return result;
            }
        };
    }

    @Test
    void zeroLimitReturnsNoElements() {
        Iterable<Integer> limited = Iterables.limit(Arrays.asList(1, 2, 3), 0);
        Iterator<Integer> iterator = limited.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void limitStopsBeforeTheSourceEnds() {
        Iterable<Integer> limited = Iterables.limit(Arrays.asList(1, 2, 3, 4), 2);

        assertEquals(Arrays.asList(1, 2), toList(limited));
    }

    @Test
    void shorterSourceEndsBeforeLimit() {
        Iterable<Integer> limited = Iterables.limit(Arrays.asList(1, 2), 5);

        assertEquals(Arrays.asList(1, 2), toList(limited));
    }

    @Test
    void infiniteSourceCanBeConsumedWithFiniteLimit() {
        Iterable<BigInteger> limited = Iterables.limit(naturals(), 4);

        assertEquals(Arrays.asList(
            BigInteger.ZERO,
            BigInteger.ONE,
            BigInteger.valueOf(2),
            BigInteger.valueOf(3)
        ), toList(limited));
    }

    @Test
    void negativeLimitIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> Iterables.limit(Arrays.asList(1, 2), -1));
    }

    private static <T> List<T> toList(Iterable<T> source) {
        List<T> result = new ArrayList<>();
        for (T item : source) {
            result.add(item);
        }
        return result;
    }
}
```

The tests never call `toList()` on an unwrapped infinite source, since that would never terminate and could exhaust memory. Always consume infinite sources through a bounding wrapper or a pipeline with a stopping condition.

## 12. Common Mistakes

- Running `while (iterator.hasNext())` on a source whose `hasNext()` always returns `true` without a quota or other stopping rule.
- Confusing unknown-size sources with infinite sources.
- Placing `limit()` before or after `filter()` without clarifying whether the requirement bounds source elements read or matching results returned.
- Assuming `filter(...).limit(n)` always terminates on an infinite source; if the predicate never matches, it can run forever.
- Using `takeWhile()` when you need to filter all matching elements at any position.
- Treating an element quota as a timeout; a blocking `next()` call can still hang indefinitely.
- Collecting an entire infinite source into a list or calling `forEach()` without a bound.
- Forgetting to close a `Stream` or resource-backed source after early termination.
- Assuming `Spliterator.estimateSize() == Long.MAX_VALUE` proves a source is infinite.
- Assuming a limiting wrapper makes the source thread-safe or handles concurrent modifications.

## Conclusion

Unbounded iteration sources require a termination policy supplied by the client or a wrapper. An element count limit creates an easy-to-understand, testable quota; `Stream.limit()` bounds the number of elements passing a pipeline stage; `takeWhile()` stops at the first element failing a predicate; short-circuit terminal operations terminate only if a decisive element is found. An element limit is not a timeout, and stopping traversal does not automatically release resources. When designing custom iterators, explicitly document quotas, stopping conditions, re-iterability, cancellation, and resource-closing responsibilities.
