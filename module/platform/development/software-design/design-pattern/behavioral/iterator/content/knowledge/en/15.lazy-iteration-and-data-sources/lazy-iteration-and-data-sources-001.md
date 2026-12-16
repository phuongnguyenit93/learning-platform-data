# Lazy Iterator: Computing or Loading Elements Only When Needed

## Lesson Objectives

A standard iterator can traverse a collection that has already been created. However, in many applications, creating all the data upfront is expensive in time or memory: results may come from complex computations, large files, database queries, paginated APIs, or an endless sequence.

**Lazy iteration** defers computing or loading an element until the caller actually needs it. Instead of producing all results upfront, the iterator produces or fetches one element at a time on demand. Client code still calls **hasNext()** and **next()** according to the Iterator contract, without needing to know where the data is computed or loaded from.

In the Iterator module, the Iterator pattern helps client code traverse elements sequentially without knowing the internal storage structure. Lazy iteration extends how this pattern is applied to data sources with high creation or retrieval costs.

After this lesson, you will be able to:

- Distinguish lazy iteration from eagerly creating the entire result list upfront.
- Design an iterator that computes elements only when **next()** is called.
- Use a single-element buffer when **hasNext()** must prefetch to determine whether data remains.
- Build an iterator that loads data page by page.
- Manage errors, resources, and early termination of iteration.
- Test that data is not loaded or computed earlier than needed.
- Recognize limitations regarding side effects, consistency, and re-iterability.

The examples use Java 11 or later. The testing section uses JUnit 5.

## 1. Eager Creation vs. Lazy Iteration

Suppose an application needs to read one million records and convert each record into a display object. The eager approach might look like this:

~~~java
List<View> views = records.stream()
        .map(this::expensiveConversion)
        .collect(Collectors.toList());

for (View view : views) {
    render(view);
}
~~~

This approach performs every conversion before the loop starts. If the user only views the first ten records, most of the work done is unnecessary.

With lazy iteration, the conversion happens as the caller retrieves each element:

~~~java
Iterator<View> views = new MappingIterator<>(
        records.iterator(),
        this::expensiveConversion
);

while (views.hasNext()) {
    render(views.next());
}
~~~

If the loop stops after ten elements, only the ten requested elements need to be converted. The iterator does not need to hold a full result list.

| Criterion | Eager Creation | Lazy Iteration |
|---|---|---|
| Time of computation | Before iteration begins | When the element is requested |
| Result memory | May require O(n) | Usually requires only O(1) or a bounded buffer |
| Early termination | Work done previously may be wasted | Avoids computing unrequested elements |
| Computation errors | May appear during list creation phase | May appear when retrieving the corresponding element |
| Infinite sources | Cannot build the entire list | Can traverse a finite segment |
| Repeating traversal | Can iterate over the created list | Depends on the ability to create a new iterator from the source |

Lazy iteration is not automatically faster in every case. If the application definitely needs every element multiple times, eager creation can avoid repeated computation. The choice depends on the number of elements actually used, element creation cost, and memory requirements.

## 2. Demand Boundary: next() or hasNext()?

There are two common types of lazy iterators.

**Compute elements in next():** if the source iterator already knows whether elements remain, the iterator can simply check the source state in **hasNext()**. The transformation only runs when **next()** is called.

**Prefetch in hasNext():** if it needs to know whether a matching element or record still exists on a remote source, the iterator may have to fetch an element ahead of time. In that case, the iterator keeps that element in a buffer and subsequent calls to **hasNext()** do not reload it.

~~~text
Caller                 Lazy Iterator              Source
    |                       |                       |
    | hasNext()             |                       |
    |---------------------->| check state           |
    |<----------------------|                       |
    |                       |                       |
    | next()                | fetch next element    |
    |---------------------->|---------------------->|
    |                       |<----------------------|
    |<----------------------| transform & return    |
~~~

If the source can answer whether elements remain without reading data, **hasNext()** does not need to compute the element. If the source needs to query or read ahead to determine if there is a result, **hasNext()** may perform I/O. What is important is not loading the same element repeatedly when the caller calls **hasNext()** multiple times.

## 3. Lazy Mapping Iterator

A mapping iterator takes a source iterator and a transformation function. It applies the function only when **next()** is called.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Function;

public final class MappingIterator<S, T> implements Iterator<T> {
    private final Iterator<? extends S> source;
    private final Function<? super S, ? extends T> mapper;

    public MappingIterator(
            Iterator<? extends S> source,
            Function<? super S, ? extends T> mapper) {
        this.source = Objects.requireNonNull(source, "source");
        this.mapper = Objects.requireNonNull(mapper, "mapper");
    }

    @Override
    public boolean hasNext() {
        return source.hasNext();
    }

    @Override
    public T next() {
        if (!source.hasNext()) {
            throw new NoSuchElementException();
        }

        S value = source.next();
        return mapper.apply(value);
    }
}
~~~

The **hasNext()** method simply delegates to the source. It does not invoke the mapper and does not retrieve an element. The **next()** method retrieves exactly one element from the source and transforms it.

Example:

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

List<String> names = List.of("An", "Bình", "Chi");
AtomicInteger conversions = new AtomicInteger();

Iterator<String> labels = new MappingIterator<>(
        names.iterator(),
        name -> {
            conversions.incrementAndGet();
            return "User: " + name;
        }
);

System.out.println(conversions.get()); // 0
System.out.println(labels.hasNext());  // true
System.out.println(labels.hasNext());  // true
System.out.println(conversions.get()); // 0

System.out.println(labels.next());     // User: An
System.out.println(conversions.get()); // 1
~~~

Two calls to **hasNext()** do not run the mapper. Only the first call to **next()** converts An.

This design is useful when the transformation is expensive and the caller might stop early. It also avoids holding a list of converted target objects.

If the mapper throws an exception, the source element has already been consumed via **source.next()**. This iterator does not automatically push the element back into the source. The caller needs to handle exceptions according to the application's policy.

## 4. Generating a Sequence on Demand

A lazy iterator can also generate elements from a rule without requiring a pre-existing list source. For example, generating a sequence of numbers starting from a value and incrementing by a step:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRangeIterator implements Iterator<Integer> {
    private final long endExclusive;
    private final long step;
    private long current;

    public IntRangeIterator(int start, int endExclusive, int step) {
        if (step <= 0) {
            throw new IllegalArgumentException("step must be positive");
        }
        if (start > endExclusive) {
            throw new IllegalArgumentException("invalid range");
        }

        this.current = start;
        this.endExclusive = endExclusive;
        this.step = step;
    }

    @Override
    public boolean hasNext() {
        return current < endExclusive;
    }

    @Override
    public Integer next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        int result = Math.toIntExact(current);
        current += step;
        return result;
    }
}
~~~

Usage:

~~~java
Iterator<Integer> range = new IntRangeIterator(2, 11, 3);

while (range.hasNext()) {
    System.out.println(range.next());
}
~~~

The output is 2, 5, 8. The numbers are generated one by one when **next()** is called. The iterator does not create a result list upfront.

An infinite source can be built using the same idea. In that case, **hasNext()** can always return true; the caller must limit the number of elements to take. Do not use an operation that collects the entire infinite source into a collection.

## 5. Loading Data Page by Page

A remote source often does not return all data in a single call. An API may return a page containing records and a cursor to request the next page.

A paged iterator can hold:

- The iterator of the current page.
- The cursor used to load the next page.
- A flag indicating whether the last page has been loaded.
- A loader responsible for calling the API or data service.

The iterator only loads a new page when the current page is exhausted and the caller requests more elements.

Example using the Page and PageLoader classes:

~~~java
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class Page<T> {
    final List<T> items;
    final String nextCursor;

    Page(List<T> items, String nextCursor) {
        this.items = List.copyOf(items);
        this.nextCursor = nextCursor;
    }
}

@FunctionalInterface
interface PageLoader<T> {
    Page<T> load(String cursor);
}

final class PagedIterator<T> implements Iterator<T> {
    private final PageLoader<T> loader;

    private Iterator<T> current = Collections.emptyIterator();
    private String cursor;
    private boolean done;

    PagedIterator(PageLoader<T> loader) {
        this.loader = Objects.requireNonNull(loader);
    }

    private void loadUntilItemAvailable() {
        while (!current.hasNext() && !done) {
            Page<T> page = Objects.requireNonNull(loader.load(cursor));

            current = page.items.iterator();
            cursor = page.nextCursor;
            done = cursor == null;
        }
    }

    @Override
    public boolean hasNext() {
        loadUntilItemAvailable();
        return current.hasNext();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return current.next();
    }
}
~~~

Usage example:

~~~java
PageLoader<String> loader = cursor -> {
    if (cursor == null) {
        return new Page<>(List.of("A", "B"), "page-2");
    }
    if (cursor.equals("page-2")) {
        return new Page<>(List.of("C"), null);
    }
    throw new IllegalArgumentException("Invalid cursor");
};

Iterator<String> items = new PagedIterator<>(loader);

System.out.println(items.next()); // A
System.out.println(items.next()); // B
System.out.println(items.next()); // C
System.out.println(items.hasNext()); // false
~~~

The first page is only loaded when the caller requests the first element. The second page is only loaded after A and B have been consumed and the iterator needs more elements. If the caller stops after B, the second page does not need to be loaded.

The loop in **loadUntilItemAvailable()** handles empty pages when a cursor is still present: it continues loading the next page until an element is found or data is exhausted. If the API may return a non-advancing cursor, you should detect repeated cursors or set a limit on consecutive empty pages to avoid an infinite loop.

The example uses **List.copyOf()**, so a page must not contain null elements. If the API allows null, choose a list-copying approach that matches the source contract.

In real-world implementations, you need to add policies for API errors, timeouts, retries, page size, and data changing between two loads. Do not let an iterator load pages in an infinite loop if the server continuously returns an unchanged cursor.

## 6. Single-Element Buffer When the Source Requires Lookahead

Some sources only know whether data remains after attempting a read. For example, an iterator reading lines from a file needs to call **readLine()** to determine the next line. If it reads the line inside **hasNext()**, it must retain that line so **next()** can return it.

State pattern:

~~~java
final class BufferedIterator<E> implements Iterator<E> {
    private final Iterator<E> source;

    private E nextElement;
    private boolean ready;
    private boolean done;

    BufferedIterator(Iterator<E> source) {
        this.source = source;
    }

    private void prepare() {
        if (ready || done) {
            return;
        }

        if (source.hasNext()) {
            nextElement = source.next();
            ready = true;
        } else {
            done = true;
        }
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public E next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        E result = nextElement;
        nextElement = null;
        ready = false;
        return result;
    }
}
~~~

In this pattern, **hasNext()** can prefetch one element from the source. However, once an element is in the buffer, subsequent calls to **hasNext()** do not read further. The element is only returned to the caller when **next()** runs.

The **ready** flag is separate from the **nextElement** value, because the source might contain null. The **done** flag avoids re-checking the source after it has already been determined that data is exhausted.

This is a suitable technique for iterators reading files, reading sockets, or converting formats if the source only determines an element's existence after a read operation. For sources with I/O cost, keep in mind that calling **hasNext()** may block while waiting for data.

## 7. Lazy File Iteration and Resource Management

Reading a large file line by line avoids loading the entire contents into memory. However, a file-reading iterator must manage the **BufferedReader** and close it when finished or when the caller stops early.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LineIterator implements Iterator<String>, AutoCloseable {
    private final BufferedReader reader;

    private String nextLine;
    private boolean ready;
    private boolean done;
    private boolean closed;

    public LineIterator(Path path) throws IOException {
        this.reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
    }

    private void prepare() {
        if (ready || done || closed) {
            return;
        }

        try {
            nextLine = reader.readLine();

            if (nextLine == null) {
                done = true;
                close();
            } else {
                ready = true;
            }
        } catch (IOException ex) {
            done = true;
            try {
                close();
            } catch (IOException closeError) {
                ex.addSuppressed(closeError);
            }
            throw new UncheckedIOException(ex);
        }
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public String next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        String result = nextLine;
        nextLine = null;
        ready = false;
        return result;
    }

    @Override
    public void close() throws IOException {
        if (!closed) {
            closed = true;
            done = true;
            ready = false;
            nextLine = null;
            reader.close();
        }
    }
}
~~~

Using with try-with-resources:

~~~java
Path path = Path.of("data.txt");

try (LineIterator lines = new LineIterator(path)) {
    int count = 0;

    while (lines.hasNext() && count < 10) {
        System.out.println(lines.next());
        count++;
    }
}
~~~

If the file has millions of lines but the application only needs the first ten, the iterator only reads up to the tenth line. When the try block ends, **close()** closes the reader even if the file has not been fully read.

If the iterator reads to the end of the file on its own, it also closes the reader when **readLine()** returns null. If reading encounters an IOException, the error is wrapped in an **UncheckedIOException** because Iterator methods do not declare checked exceptions; any resource-closing error is attached as a suppressed exception if present.

Lazy iteration can hold resources open for a long time. When the caller stops early, there must be an explicit way to close the resource. Do not rely on the garbage collector to close files, sockets, or database cursors.

## 8. Lazy Evaluation and Side Effects

A lazy computation is executed later than when the iterator is created. Therefore, the timing of side effects is also delayed.

~~~java
Iterator<String> iterator = new MappingIterator<>(
        names.iterator(),
        name -> {
            auditLog(name);
            return normalize(name);
        }
);
~~~

Creating the iterator does not write logs. Logs are only written when the caller calls **next()** and the mapper processes the element.

This has several consequences:

- If the iterator is never consumed, the mapper may never run at all.
- If the caller only retrieves part of the data, side effects only happen for the retrieved part.
- If the caller creates a new iterator and traverses again, the mapper may run again and repeat side effects.
- If the mapper reads external state, results may differ between traversals.

Therefore, prefer pure mappers and predicates: the same input produces the same output, without writing data, sending notifications, or depending on mutable external state.

If side effects must be performed, clearly specify whether the operation is triggered when **next()** returns the element or when source data is loaded. Do not assume that creating the iterator has already performed the work.

## 9. Errors Appearing at Usage Time

With lazy processing, errors may not appear when creating the iterator. They appear when the caller requests the element that triggers the error.

~~~java
Iterator<Integer> values = new MappingIterator<>(
        List.of("10", "20", "bad", "40").iterator(),
        Integer::parseInt
);

System.out.println("Iterator created");

System.out.println(values.next()); // 10
System.out.println(values.next()); // 20
System.out.println(values.next()); // NumberFormatException
~~~

Creating the iterator does not convert the strings. The first two `next` calls convert successfully. The next call encounters "bad" and throws **NumberFormatException**.

For iterators loading data from an API, network or authentication errors may also appear when calling **hasNext()** or **next()**, depending on whether the design prefetches.

Do not catch all exceptions and return false from **hasNext()**. False means the iterator has determined no elements remain; a data loading failure means the result could not be determined yet. Turning an error into false can cause the application to mistake missing data for a normal end of the source.

Choose a clear policy:

- Propagate the exception for the caller to handle.
- Wrap checked exceptions in an unchecked exception preserving the root cause.
- Use a result type that represents errors if the business API needs to continue processing record by record.
- Only retry retryable errors with bounded time and attempt policies.

## 10. Single-Use Sources and Re-iterability

An **Iterable** normally provides a new iterator on each call to **iterator()**. However, that does not mean every data source can replay the same data.

An in-memory list can create multiple independent iterators:

~~~java
List<String> names = List.of("An", "Bình");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();
~~~

Both iterators start from the beginning of the list.

Conversely, a source reading a socket or database result cursor may only be consumable once. If you wrap that source in an Iterable and return the same iterator again, the second traversal may receive an iterator that is already at the end or closed.

API design needs to clarify:

- Does each call to **iterator()** open a new connection or query?
- Can the source be re-read or is it single-use only?
- Who owns and closes the resource?
- If the iterator is not fully consumed, how is the resource released?
- Are two iterators allowed to read the same source concurrently?

Do not implement **Iterable** if you cannot meet the API's usage expectations without clearly documenting the limitations. For a single-use source, you can directly return an **Iterator** or an abstraction with **close()** and a clear lifecycle contract.

## 11. Testing Laziness with JUnit 5

Tests should measure when computation or data loading happens. A simple way is to use **AtomicInteger** to count how many times the mapper runs.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LazyIterationTest {

    @Test
    void mappingRunsOnlyWhenNextIsCalled() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> iterator = new MappingIterator<>(
                List.of(1, 2, 3).iterator(),
                value -> {
                    calls.incrementAndGet();
                    return value * 10;
                }
        );

        assertEquals(0, calls.get());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(0, calls.get());

        assertEquals(10, iterator.next());
        assertEquals(1, calls.get());

        assertEquals(20, iterator.next());
        assertEquals(2, calls.get());
    }

    @Test
    void stoppingEarlyDoesNotMapRemainingElements() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> iterator = new MappingIterator<>(
                List.of(1, 2, 3, 4, 5).iterator(),
                value -> {
                    calls.incrementAndGet();
                    return value * 2;
                }
        );

        assertEquals(2, iterator.next());
        assertEquals(1, calls.get());

        assertEquals(4, iterator.next());
        assertEquals(2, calls.get());
    }

    @Test
    void mappingPreservesSourceOrderAndCount() {
        Iterator<String> iterator = new MappingIterator<>(
                List.of(1, 2, 3).iterator(),
                value -> "item-" + value
        );

        List<String> actual = new ArrayList<>();
        while (iterator.hasNext()) {
            actual.add(iterator.next());
        }

        assertEquals(
                List.of("item-1", "item-2", "item-3"),
                actual
        );
    }

    @Test
    void nextAfterSourceExhaustionThrows() {
        Iterator<Integer> iterator = new MappingIterator<>(
                List.<Integer>of().iterator(),
                value -> value * 2
        );

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void mapperFailureAppearsWhenElementIsRequested() {
        Iterator<Integer> iterator = new MappingIterator<>(
                List.of("1", "bad", "3").iterator(),
                Integer::parseInt
        );

        assertEquals(1, iterator.next());

        assertThrows(
                NumberFormatException.class,
                iterator::next
        );
    }

    @Test
    void pagedIteratorLoadsNextPageOnlyWhenNeeded() {
        AtomicInteger pageLoads = new AtomicInteger();

        PageLoader<String> loader = cursor -> {
            pageLoads.incrementAndGet();

            if (cursor == null) {
                return new Page<>(List.of("A", "B"), "next");
            }
            return new Page<>(List.of("C"), null);
        };

        Iterator<String> iterator = new PagedIterator<>(loader);

        assertEquals(0, pageLoads.get());

        assertEquals("A", iterator.next());
        assertEquals(1, pageLoads.get());

        assertEquals("B", iterator.next());
        assertEquals(1, pageLoads.get());

        assertEquals("C", iterator.next());
        assertEquals(2, pageLoads.get());

        assertFalse(iterator.hasNext());
        assertEquals(2, pageLoads.get());
    }
}
~~~

The tests verify:

- Creating the iterator does not run the mapper.
- Calling **hasNext()** does not run the mapper in MappingIterator.
- Each successful **next()** runs the mapper only once.
- Stopping early does not convert remaining elements.
- Result order and count are preserved.
- Mapper failures appear when the corresponding element is requested.
- The next page is only loaded when the current page is exhausted and more data is needed.

The pagination test above uses a synchronous loader and a stable source. With real APIs, you should add tests for timeouts, network errors, empty pages, repeated cursors, retries, and resource closing.

## 12. Complexity and Trade-offs

A lazy mapping iterator can use **O(1)** auxiliary space because it only holds the source iterator and mapper. A paged iterator holds one current page, so auxiliary space is **O(p)** where p is the page size. A file-reading iterator holds one buffered line and the reader, in addition to the reader's internal buffer.

Time cost depends on the loading boundary:

- MappingIterator has O(1) overhead beyond the mapper cost per next call.
- A range iterator has O(1) cost to generate each element.
- PagedIterator may have high network cost on the hasNext/next call that triggers loading a page.
- A file-reading iterator may block while reading data.

Lazy iteration reduces unnecessary work when the caller stops early. In return, costs and errors are shifted to consumption time. If the same element needs to be used multiple times, you must decide whether to cache results or recompute them. Caching avoids repeated computation but increases memory usage and raises questions about data freshness.

There is no single lazy iteration policy that fits every source. Choose buffer size, retry strategy, resource closing timing, and re-iterability according to the data source's requirements.

## 13. Checklist When Designing a Lazy Iterator

1. Is the element computed or loaded in **hasNext()** or **next()**?
2. Does creating the iterator perform I/O or expensive computation?
3. If hasNext() must read ahead, is the read element stored for next() to return?
4. Does calling hasNext() multiple times reload the same element or page?
5. If the caller stops early, are unrequested elements avoided from being computed?
6. Is the source reusable or single-use only?
7. Who owns and closes resources such as files, sockets, or database cursors?
8. At what point do errors appear, and are they distinguished from the exhausted state?
9. Do mappers or predicates have side effects that make re-iteration cause duplicate side effects?
10. Is the buffer bounded, and can it handle null if the source allows it?
11. Can the paginated API return empty pages or non-advancing cursors?
12. Have tests verified that computation and data loading occur only when needed?

## Self-Assessment

1. How does lazy iteration differ from eagerly creating the entire result list upfront?
2. Why can MappingIterator let **hasNext()** simply delegate to the source?
3. In MappingIterator, when is the mapper called?
4. When a source only determines whether data remains after reading, why does the iterator need a buffer?
5. Why does a paged iterator only load the next page when the current page is exhausted?
6. When the caller stops early, what kinds of costs does lazy iteration save?
7. Why does a file-reading iterator need a resource-closing mechanism?
8. When do errors in lazy computation typically appear?
9. Why should data loading errors not be turned into a **hasNext() == false** result?
10. Why might a lazy data source not support re-iteration?
11. What does the auxiliary memory of a mapping iterator and a paged iterator depend on?
12. What should be tested to prove that data is only computed or loaded when requested by the caller?

**Answer Hints:** Lazy iteration defers element creation until the caller requests it; it avoids creating unused data upfront. MappingIterator can check the source via hasNext() and only run the mapper in next(). If the source needs lookahead to determine whether elements remain, the iterator must store the result in a buffer to avoid losing the element. A paged iterator loads a new page when the current page is exhausted and more is requested. Stopping early avoids computation, I/O, and allocation for unused elements. A file-reading iterator must close its reader when exhausted or when the caller stops. Errors typically appear when hasNext() or next() triggers computation/loading; errors must not be confused with data exhaustion. Socket or cursor sources may be single-use only. Tests should count how many times the mapper or loader runs and verify that check calls do not trigger extra work.
