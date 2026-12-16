# Preparing the Next Element So hasNext() Never Drops Data

A custom iterator sometimes has to read data from a source that only offers an operation to fetch the next element. That read operation may consume data immediately: reading a token from a parser, receiving a record from a stream, taking a message from a queue, or receiving an event from an API. If `hasNext()` is implemented by calling the source's read operation every time the client checks, the iterator can drop elements whenever `hasNext()` is called multiple times before `next()`.

The solution is a **lookahead buffer**: the first time `hasNext()` needs to know whether an element exists, the iterator reads ahead at most one element and stores it in a buffer. Subsequent `hasNext()` calls simply inspect the buffer state. `next()` retrieves the prepared element and clears the buffer state so the next read can proceed. As a result, `hasNext()` can be called repeatedly without dropping, duplicating, or consuming more elements than requested.

## Objectives

After this lesson, you will be able to:

- Recognize pull-based data sources that consume data on read-ahead.
- Explain why `hasNext()` must be idempotent during a stable iterator pass.
- Implement a lookahead buffer that holds only one next element.
- Distinguish between element-ready, source-exhausted, and source-read-error states.
- Handle `null` elements without confusing them with an end-of-source signal.
- Test repeated `hasNext()` calls, direct `next()` calls, empty sources, and source failures.

## The Problem When Reading Ahead Inside hasNext()

The standard `Iterator<E>` contract specifies that `hasNext()` answers whether elements remain to be iterated; it must not lose the element that `next()` is supposed to return. With in-memory collections, checking is usually simple: compare a cursor against the size. However, a pull source might only provide a `readNext()` operation that pulls an element out of the source.

Suppose the source has tokens `A`, `B`, `C`. A buggy implementation calls `readNext()` on every `hasNext()` call:

```java
// Wrong: each check consumes another token.
public boolean hasNext() {
    nextItem = source.readNext();
    return nextItem != null;
}
```

A client might write:

```java
while (iterator.hasNext()) {
    if (someCondition()) {
        continue;
    }
    process(iterator.next());
}
```

If `hasNext()` is called twice in a row, the first call reads `A` and stores it, and the second call reads `B` and overwrites `A`. When `next()` runs, `A` has been dropped from the traversal. The same bug happens when a client calls `hasNext()` multiple times to verify availability before deciding to take the element.

The desired behavior is:

1. If no element is prepared yet, read the source once.
2. Store that element in the buffer and mark it as prepared.
3. All subsequent `hasNext()` calls return `true` without reading the source again.
4. `next()` returns the buffered element, clears the buffer, and allows the next element to be prepared.

```mermaid
stateDiagram-v2
    [*] --> NEEDS_FETCH
    NEEDS_FETCH --> READY: pull returns an item
    NEEDS_FETCH --> EXHAUSTED: pull signals end of source
    READY --> READY: hasNext() / true
    READY --> NEEDS_FETCH: next() consumes buffered item
    EXHAUSTED --> EXHAUSTED: hasNext() / false
    EXHAUSTED --> EXHAUSTED: next() / NoSuchElementException
```

## Contract of the Lookahead Buffer

An iterator using a lookahead buffer needs to represent at least three states:

| State | Meaning | `hasNext()` | `next()` |
|---|---|---|---|
| `NEEDS_FETCH` | Next element not yet prepared | Read source once to determine state | Must also prepare before returning element |
| `READY` | One element is in the buffer | Return `true`, do not read source | Return buffered element and transition to `NEEDS_FETCH` |
| `EXHAUSTED` | Source signaled end | Return `false`, do not read source again | Throw `NoSuchElementException` |

Crucially, `READY` must be able to store a `null` value if the source permits `null`. Do not use `bufferedItem == null` to mean both "no element yet" and "the element is null." Use a separate flag like `prepared`, or a state enum, to decouple iterator state from element value.

Similarly, do not use `null` to represent end-of-source if `null` is valid data. The source needs a distinct end signal, such as `PullResult.end()`, a result type with an `isEnd` field, or another explicit protocol. If the source API guarantees it never returns `null` for an element, `null` may serve as a sentinel, but that restriction must be documented in the contract.

## Designing a Result Type for a Pull Source

The example in this lesson uses a pull source with a `pull()` method. Each call consumes at most one element and returns one of two outcomes: an item or end-of-source. `PullResult<T>` uses a separate `end` flag, so element values may be `null`.

```java
public final class PullResult<T> {
    private final boolean end;
    private final T value;

    private PullResult(boolean end, T value) {
        this.end = end;
        this.value = value;
    }

    public static <T> PullResult<T> item(T value) {
        return new PullResult<>(false, value);
    }

    public static <T> PullResult<T> end() {
        return new PullResult<>(true, null);
    }

    public boolean isEnd() {
        return end;
    }

    public T value() {
        if (end) {
            throw new IllegalStateException("End result has no element");
        }
        return value;
    }
}
```

Source interface:

```java
@FunctionalInterface
public interface PullSource<T> {
    // Each call consumes one element or returns the end signal.
    PullResult<T> pull();
}
```

In a real project, place each `public` type in its own Java file. The contract of `PullSource<T>` should be clearly specified:

- Each `item(value)` result represents exactly one element pulled from the source.
- `end()` is a stable end signal; once received, the iterator does not call the source again.
- `item(null)` is a valid element if the data domain permits `null`.
- The source does not return `null` instead of a `PullResult`; the iterator treats that as a contract violation.
- If `pull()` throws an error, the source should have a defined policy on whether data was consumed. The iterator must decide whether to allow retries or remember the failure.

Another API might use `Optional<T>` if `null` elements are forbidden. When `null` is valid data, `Optional<T>` cannot directly represent `Optional.of(null)`, making a dedicated result type like the one above safer.

## Implementing LookaheadIterator<T>

The iterator below holds at most one element. `prepareNext()` is the only place that calls `source.pull()`. Both `hasNext()` and `next()` can invoke it; if an element is already prepared or the source has ended, it does not read further.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class LookaheadIterator<T> implements Iterator<T> {
    private final PullSource<T> source;

    private boolean prepared;
    private boolean exhausted;
    private T bufferedItem;
    private RuntimeException failure;

    public LookaheadIterator(PullSource<T> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    private void prepareNext() {
        if (failure != null) {
            throw failure;
        }
        if (prepared || exhausted) {
            return;
        }

        try {
            PullResult<T> result = Objects.requireNonNull(
                    source.pull(), "source.pull() must return a PullResult");

            if (result.isEnd()) {
                exhausted = true;
                bufferedItem = null;
            } else {
                bufferedItem = result.value();
                prepared = true;
            }
        } catch (RuntimeException ex) {
            // Do not call pull() again after an error that may have occurred after the source advanced.
            failure = ex;
            throw ex;
        }
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return prepared;
    }

    @Override
    public T next() {
        prepareNext();
        if (!prepared) {
            throw new NoSuchElementException("Source has no more elements");
        }

        T item = bufferedItem;
        bufferedItem = null;
        prepared = false;
        return item;
    }
}
```

### Why Doesn't hasNext() Read Repeatedly?

On the first `hasNext()` call, `prepared` is `false` and `exhausted` is `false`, so `prepareNext()` calls `source.pull()`. If it receives `item(A)`, the iterator stores `A` and sets `prepared = true`. The second `hasNext()` call sees `prepared == true` and returns without calling the source.

When `next()` runs, it calls `prepareNext()` to also support clients calling `next()` without calling `hasNext()` first. If the buffer is already ready, no new source read happens. After retrieving the element, the iterator clears the buffer and sets `prepared = false`. Only the next query can fetch the following element from the source.

### Why Is the exhausted State Needed?

When the source returns `end()`, the iterator sets `exhausted = true`. From then on, `hasNext()` always returns `false`, and `next()` always throws `NoSuchElementException`. The source is never called again after EOF. This is important for sources with expensive read operations, network sources, or sources where reading past EOF can cause errors.

### Why Remember Source Failures?

If `pull()` throws a runtime exception after already advancing the internal read position of the source, calling `pull()` again might skip data or resume from an undefined state. Storing the error in `failure` moves the iterator into a stable failed state: subsequent operations rethrow the recorded error instead of silently trying to read onward. This is the policy of the example; a source capable of safe retries may choose a different contract, provided it is clearly defined.

## Forward-Only Token Source Example

A simple tokenizer can supply data by pulling the next token. Suppose the source holds a list of tokens and only exposes a `pull()` operation:

```java
import java.util.List;

final class ListTokenSource implements PullSource<String> {
    private final List<String> tokens;
    private int cursor;

    ListTokenSource(List<String> tokens) {
        this.tokens = tokens;
    }

    @Override
    public PullResult<String> pull() {
        if (cursor >= tokens.size()) {
            return PullResult.end();
        }
        return PullResult.item(tokens.get(cursor++));
    }
}
```

Using the iterator:

```java
ListTokenSource source = new ListTokenSource(List.of("SELECT", "name", "FROM", "users"));
LookaheadIterator<String> tokens = new LookaheadIterator<>(source);

if (tokens.hasNext()) {
    System.out.println(tokens.hasNext()); // true, does not consume another token
    System.out.println(tokens.next());    // SELECT
}

while (tokens.hasNext()) {
    System.out.println(tokens.next());
}
```

The source advances when `pull()` is called, yet the iterator calls `pull()` only once per prepared element. Clients can call `hasNext()` repeatedly before taking a token without losing data.

## Call Sequence and Source Read Counts

With a source returning A, B, and then EOF, operations behave as follows:

| Client Operation | Result | Cumulative `pull()` Calls |
|---|---|---:|
| `hasNext()` | `true`, A buffered | 1 |
| `hasNext()` | `true`, still A | 1 |
| `hasNext()` | `true`, still A | 1 |
| `next()` | Returns A, clears buffer | 1 |
| `next()` | Prepares and returns B | 2 |
| `hasNext()` | Reads EOF, returns `false` | 3 |
| `hasNext()` | `false`, source not called again | 3 |
| `next()` | Throws `NoSuchElementException` | 3 |

The lookahead buffer holds at most one element, so auxiliary memory is O(1), excluding memory managed by the source itself. If multiple elements of lookahead are needed, a bounded queue can be used as a buffer; in that case, define how many elements are prefetched and the behavior when the buffer is full.

## Comparison with a Source Iterator That Already Has hasNext()

Not every adapter needs to build its own lookahead buffer. If the source already provides a standard-compliant `Iterator<T>`, the source's `hasNext()` must already allow repeated calls without dropping elements. The adapter can delegate directly:

```java
final class DelegatingIterator<T> implements Iterator<T> {
    private final Iterator<T> source;

    DelegatingIterator(Iterator<T> source) {
        this.source = source;
    }

    @Override
    public boolean hasNext() {
        return source.hasNext();
    }

    @Override
    public T next() {
        return source.next();
    }
}
```

A lookahead buffer is needed when the source only exposes a consuming pull operation, or when checking "are there more elements?" requires reading ahead. Avoid adding a buffer if the source already provides a stable lookahead contract and direct delegation suffices.

## Testing with JUnit 5

Tests should verify both return values and how many times the source is invoked. Using a mock source with a call counter catches bugs where `hasNext()` reads repeatedly:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LookaheadIteratorTest {
    private static <T> PullSource<T> sourceOf(List<T> values) {
        return new PullSource<>() {
            private int cursor;

            @Override
            public PullResult<T> pull() {
                if (cursor >= values.size()) {
                    return PullResult.end();
                }
                return PullResult.item(values.get(cursor++));
            }
        };
    }

    @Test
    void repeatedHasNextDoesNotConsumeAnotherItem() {
        AtomicInteger calls = new AtomicInteger();
        PullSource<String> source = () -> {
            int call = calls.getAndIncrement();
            if (call == 0) return PullResult.item("A");
            if (call == 1) return PullResult.item("B");
            return PullResult.end();
        };

        LookaheadIterator<String> iterator = new LookaheadIterator<>(source);

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(1, calls.get());
        assertEquals("A", iterator.next());
        assertEquals(1, calls.get());
        assertEquals("B", iterator.next());
        assertEquals(2, calls.get());
    }

    @Test
    void nextCanBeCalledWithoutCallingHasNextFirst() {
        LookaheadIterator<String> iterator =
                new LookaheadIterator<>(sourceOf(List.of("A", "B")));

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void emptySourceIsRememberedAfterFirstCheck() {
        AtomicInteger calls = new AtomicInteger();
        PullSource<String> source = () -> {
            calls.incrementAndGet();
            return PullResult.end();
        };
        LookaheadIterator<String> iterator = new LookaheadIterator<>(source);

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertEquals(1, calls.get());
    }

    @Test
    void nullCanBeAnActualElement() {
        LookaheadIterator<String> iterator =
                new LookaheadIterator<>(sourceOf(Arrays.asList(null, "B")));

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void sourceFailureIsNotRetriedImplicitly() {
        AtomicInteger calls = new AtomicInteger();
        IllegalStateException failure = new IllegalStateException("read failed");
        PullSource<String> source = () -> {
            calls.incrementAndGet();
            throw failure;
        };
        LookaheadIterator<String> iterator = new LookaheadIterator<>(source);

        assertSame(failure, assertThrows(IllegalStateException.class, iterator::hasNext));
        assertSame(failure, assertThrows(IllegalStateException.class, iterator::next));
        assertEquals(1, calls.get());
    }

    @Test
    void eachPreparedItemIsReturnedExactlyOnce() {
        LookaheadIterator<Integer> iterator =
                new LookaheadIterator<>(sourceOf(List.of(10, 20, 30)));

        assertTrue(iterator.hasNext());
        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals(30, iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

`sourceOf` in the example accepts `List<T>` so that `null` elements can be tested using `Arrays.asList(null, "B")`; `List.of(...)` does not accept `null`. Each `pull()` call increments the cursor once and returns EOF stably.

Key test cases:

| Case | What to Verify |
|---|---|
| Repeated `hasNext()` calls | Source is called only once for the buffered element |
| Direct `next()` call | Iterator prepares the element itself before returning |
| Empty source | EOF is remembered; source is not queried again |
| `null` element | `hasNext()` still returns `true`; `next()` returns `null` validly |
| Source throws error | Error is remembered per example policy; source is not implicitly retried |
| Full source traversal | Each element is returned once; `next()` after EOF throws `NoSuchElementException` |

## Common Mistakes

- **Reading the source on every `hasNext()` call:** consecutive checks consume multiple elements and overwrite the previously read element.
- **Using `null` for both element and EOF:** the iterator cannot distinguish a valid `null` value from end-of-source.
- **Forgetting to clear the `prepared` flag after `next()`:** the returned element may be returned again.
- **Clearing the buffer before saving to a local variable:** clients may receive `null` or lose the element.
- **Not remembering EOF:** every `hasNext()` after source exhaustion keeps calling the source, causing redundant reads or errors.
- **Making `next()` rely on the client calling `hasNext()` first:** violates normal iterator usage; `next()` must prepare if necessary.
- **Retrying the source after a failure without a retry contract:** if the failed read consumed data, retrying can skip an element.
- **Sharing one buffer across iterators:** multiple traversals contend for prepared elements. Each iterator needs its own buffer state unless the API is explicitly designed as a single-consumer stream.

## Key Takeaways

When a source only provides a consuming pull operation, an iterator needs a lookahead buffer so `hasNext()` does not read away data. Separate the "prepared," "exhausted," and element value states; `null` should not simultaneously represent EOF if it can be valid data. `hasNext()` prepares once and returns a stable result; `next()` retrieves the buffered element, clears buffer state, and allows the next element to be read. Testing source call counts is a direct way to catch repeated read-ahead bugs.
