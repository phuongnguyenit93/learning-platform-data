# Resource Lifecycle Management Because Iterator Has No Resource-Closing Contract

`Iterator<E>` only defines how to traverse elements through `hasNext()`, `next()`, and the optional `remove()` operation. This interface does not extend `AutoCloseable` and has no `close()` method. Therefore, when an iterator reads data from a source that requires releasing resources—such as a file, socket, database cursor, or I/O stream—finishing traversal or stopping midway does not automatically close the source.

This is an important point when combining Iterator with lazy iteration and real-world data sources. An iterator may read one element at a time only when the client requests it, while the underlying resource still needs to be closed on time. This lesson explains how to determine resource ownership, use try-with-resources, design a `CloseableIterator` when the API must represent lifecycles, and handle early termination or exceptions.

## 1. Iterator Does Not Imply a Closeable Resource

The standard `Iterator<E>` contract focuses on fetching the next element:

- `hasNext()` checks whether an element remains.
- `next()` returns the next element or throws `NoSuchElementException` when exhausted.
- `remove()` is an optional operation on the most recently returned element.

No method in this interface notifies the source that the client has finished using the data source. An iterator over an `ArrayList` normally owns no external resources and thus needs no closing. In contrast, an iterator wrapping a `BufferedReader` or `ResultSet` may depend on resources that must be released.

Dangerous example:

~~~java
Iterator<String> lines =
    Files.lines(path, StandardCharsets.UTF_8).iterator();

while (lines.hasNext()) {
    System.out.println(lines.next());
}
~~~

`Files.lines()` returns a lazy `Stream<String>`, and that stream holds an open file resource. The snippet keeps only the iterator; the reference to the stream owning the resource has been discarded. When the loop finishes, `Iterator` has no way to call `close()` on the stream. The file handle may remain open until the resource is closed by other means.

You must retain the object that owns the resource and close it deterministically. Do not assume that an iterator closes itself when `hasNext()` returns `false` or when the client drops references to it.

## 2. Determining Who Owns the Resource

Before designing an iterator, clearly determine who opens and who is responsible for closing the resource. There are two common models:

| Model | Responsibility | Example |
|---|---|---|
| Caller owns the resource | Caller opens, creates an iterator to read, and closes the resource in the same scope | Caller opens a `Stream`, gets the stream's iterator, and uses try-with-resources on the stream |
| Iterator owns the resource | Factory opens the resource and transfers ownership to a closeable iterator object | `openLines(path)` returns `CloseableIterator<String>` |

Key rule: every resource needs one clear owner responsible for closing it. If the iterator only borrows a resource managed by the caller, the iterator should not unilaterally close that resource. If a factory returns an iterator that owns a resource, the caller must know and invoke `close()`.

An API that returns only `Iterator<E>` while silently opening a file or socket creates an incomplete contract. The client does not know what needs closing, when to close it, or who is responsible for releasing it.

## 3. Using try-with-resources When the Caller Owns the Stream

Java's `Stream<T>` extends `AutoCloseable`. When using a stream as the source for an iterator, the caller can keep the stream in try-with-resources and only obtain the iterator inside that scope:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.stream.Stream;

public class ReadLines {
    public static void printLines(Path path) throws IOException {
        try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {

            Iterator<String> iterator = lines.iterator();

            while (iterator.hasNext()) {
                String line = iterator.next();
                System.out.println(line);
            }
        }
    }
}
~~~

Upon exiting the `try` block, the stream is closed whether the loop completes normally or throws an exception. The iterator is used only within the scope where the stream remains open.

This approach also handles early termination:

~~~java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {

    Iterator<String> iterator = lines.iterator();

    while (iterator.hasNext()) {
        String line = iterator.next();

        if (line.startsWith("ERROR")) {
            break;
        }

        process(line);
    }
}
~~~

The `break` statement only exits the loop; it does not close the stream. However, because the loop sits inside try-with-resources, the stream is still closed when the try block ends. Likewise, a `return` inside the try block also triggers closing.

Do not write `Files.lines(path).iterator()` and pass the iterator elsewhere while discarding the stream. If ownership must be transferred to another API, that API must retain and close the stream or return a closeable handle.

## 4. Creating CloseableIterator When the Iterator Owns the Source

If an API needs to return an iterator that also manages resources, you can define a dedicated interface extending both `Iterator<E>` and `AutoCloseable`:

~~~java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<E>
        extends Iterator<E>, AutoCloseable {

    @Override
    void close() throws IOException;
}
~~~

This is an application-defined interface, not a standard Java Collections Framework interface. It adds the guarantee that the caller can close the iterator and the resources it owns.

An adapter wrapping a stream can be implemented as follows:

~~~java
import java.io.IOException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.stream.Stream;

public final class StreamBackedIterator<E>
        implements CloseableIterator<E> {

    private final Stream<E> stream;
    private final Iterator<E> delegate;
    private boolean closed;

    public StreamBackedIterator(Stream<E> stream) {
        this.stream = Objects.requireNonNull(stream, "stream");
        this.delegate = stream.iterator();
    }

    @Override
    public boolean hasNext() {
        return !closed && delegate.hasNext();
    }

    @Override
    public E next() {
        if (closed) {
            throw new NoSuchElementException(
                "Iterator has been closed."
            );
        }

        return delegate.next();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "StreamBackedIterator only supports reading."
        );
    }

    @Override
    public void close() throws IOException {
        if (!closed) {
            closed = true;
            stream.close();
        }
    }
}
~~~

Points to note:

1. The adapter holds both the stream and the iterator provided by the stream. The stream is the owned resource; the iterator is merely the traversal interface.
2. The constructor takes ownership of the stream. After handing the stream to the adapter, the caller should not continue using the stream independently.
3. `close()` can be called multiple times without double-closing. The `closed` flag makes the close operation idempotent.
4. `hasNext()` after closing returns `false`; `next()` after closing throws `NoSuchElementException`.
5. `remove()` is explicitly declared unsupported.
6. The adapter does not auto-close when the source is exhausted. The caller must still call `close()`, typically via try-with-resources.

`Stream.close()` does not declare checked exceptions, but the `CloseableIterator` interface allows other implementations closing resources to throw `IOException`. This adapter can declare a narrower signature or keep the interface signature as is.

## 5. Factories Opening Sources and Transferring Ownership

A factory keeps the client from needing to know the details of creating the stream:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public final class LineIterators {
    private LineIterators() {
    }

    public static CloseableIterator<String> openLines(Path path)
            throws IOException {

        Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8);

        return new StreamBackedIterator<>(lines);
    }
}
~~~

Client usage:

~~~java
Path path = Path.of("application.log");

try (CloseableIterator<String> lines =
         LineIterators.openLines(path)) {

    while (lines.hasNext()) {
        String line = lines.next();

        if (line.contains("FATAL")) {
            System.out.println(line);
            break;
        }
    }
}
~~~

Here, the factory opens the file and hands ownership of the stream to `StreamBackedIterator`. The caller receives an object that is both iterable and closeable. Even if the client breaks on the first line containing `FATAL`, the try block still closes the iterator and the stream.

The example uses `Path.of()`, which requires Java 11. For Java 8, you can replace it with `Paths.get("application.log")`.

A good factory must clarify whether the resource is already open when the factory returns or only opened on the first call. In the example above, `Files.lines()` opens the source and returns a lazy stream; reading the contents occurs as the iterator is consumed. The resource already needs management from the moment the stream is created.

## 6. Close Resources When Exhausted or Only When the Caller Closes?

There are two common policies:

- **Caller closes explicitly:** the iterator keeps the resource open until the caller calls `close()`, even after data is exhausted.
- **Auto-close on exhaustion:** the iterator closes the resource as soon as it confirms no elements remain, though the caller still needs to close it in a finally block or try-with-resources to handle early termination.

No policy fits every source. Auto-closing on exhaustion can save resources sooner, but `hasNext()` does not declare checked exceptions. If the close operation can throw `IOException`, the implementation must decide how to convert or store that error. Explicit caller closing is usually simpler because release happens at one easily controlled point.

For `StreamBackedIterator` above, the policy is explicit caller closing. Therefore:

~~~java
try (CloseableIterator<String> iterator =
         LineIterators.openLines(path)) {

    while (iterator.hasNext()) {
        consume(iterator.next());
    }
}
~~~

Even when the loop reads the entire source, try-with-resources still calls `close()`. There is no need to rely on `hasNext()` to close the resource.

If you want auto-closing upon exhaustion, explicitly specify the behavior of `hasNext()`, `next()`, and `close()`; test normal exhaustion, early termination, and read errors. Do not make the caller guess whether the iterator has already closed itself.

## 7. Early Exit, Return, and Exceptions

A lazy iterator may hold a file descriptor, socket, or cursor while the client processes data. All of the following control flows must be accounted for:

| Situation | Risk Without Lifecycle Management | How to Guarantee Closing |
|---|---|---|
| Exhausting the source | Resource stays open if iterator does not auto-close | try-with-resources |
| `break` out of loop | `hasNext()` is not called again, source may not be exhausted | try-with-resources outside the loop |
| Early `return` | Code after the loop does not execute | return inside the try block |
| Predicate or element processing throws | Traversal flow aborts abruptly | try-with-resources closes automatically |
| Source read encounters I/O error | Resource may still remain open | Close inside try-with-resources |
| Caller forgets to call close | File handle or connection leak | Use an API returning AutoCloseable and place immediately in try-with-resources |

Example ensuring closure when processing throws an exception:

~~~java
try (CloseableIterator<String> iterator =
         LineIterators.openLines(path)) {

    while (iterator.hasNext()) {
        String line = iterator.next();
        process(line); // May throw RuntimeException.
    }
}
~~~

If `process()` throws an exception, Java still invokes `close()` before propagating the exception outward. If closing also throws an exception, try-with-resources preserves the primary exception and adds the closing error to its suppressed exceptions list. This is better than hand-writing multiple try/catch/finally branches where the original error can easily be lost.

## 8. JDBC Data Sources and Nested Ownership

A JDBC query typically involves multiple resources with interdependent lifecycles:

- `Connection` represents the connection to the database.
- `PreparedStatement` executes the query on the connection.
- `ResultSet` holds the result cursor for reading row by row.

If an iterator wraps a `ResultSet`, determine whether the iterator owns the entire resource chain or only borrows `ResultSet`. Do not leave ambiguous dual ownership between two objects.

A simple option is for the caller to own all three resources in the same try-with-resources block while the iterator merely borrows `ResultSet`:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT id, name FROM customers ORDER BY id");
     ResultSet resultSet = statement.executeQuery()) {

    Iterator<Customer> customers =
        new ResultSetCustomerIterator(resultSet);

    while (customers.hasNext()) {
        Customer customer = customers.next();
        process(customer);
    }
}
~~~

In this design, `ResultSetCustomerIterator` does not close the result set. The caller owns the connection, statement, and result set; try-with-resources closes them in reverse order of declaration. When the loop exits early or throws an exception, the resources are still released.

If an API returns the iterator outside the scope of the try block, the result set will be closed before the client finishes using it. Therefore, an iterator must not escape the lifetime scope of the resource it borrows.

If you want to return a closeable JDBC cursor, create a handle type that clearly owns the required resources, such as `CustomerCursor implements Iterator<Customer>, AutoCloseable`. In that case, `close()` must close the result set and statement in the appropriate order; the connection should only be closed if the cursor actually owns that connection.

## 9. Do Not Let Wrappers Lose Close Ownership

Iterator wrappers are often chained: filtering, mapping, limiting element counts, or logging. If a wrapper wraps a closeable source but only exposes `Iterator<E>`, close ownership can be lost along the chain.

Example of a wrapper chain:

~~~text
File Stream
    |
    v
Source Iterator
    |
    v
Filtering Iterator
    |
    v
Mapping Iterator
    |
    v
Client
~~~

If a filtering or mapping iterator owns an outer wrapper without preserving a path to the original resource, the client cannot close the file stream. There are two design directions:

1. Keep the resource in an outer scope: the caller manages the stream and wrapper iterators only borrow the source iterator.
2. Propagate ownership through the entire chain: every wrapper is closeable and, when closed, forwards closing to the source it owns.

Do not automatically close the source iterator if the wrapper only borrows it. A source might be used elsewhere or managed by the caller. Ownership must be explicitly documented in constructors, factories, and API documentation.

If designing a family of closeable wrappers, standardize the behavior: whether closing a wrapper closes the source, whether closing multiple times is safe, what operations return after closing, and how closing errors are propagated.

## 10. Distinguishing Iterator, Stream, and Spliterator on Lifecycle

| API | Can Iterate Lazily? | Has Close Contract? | Notes |
|---|---|---|---|
| `Iterator<E>` | Possibly | No | Only describes element traversal |
| `Iterable<E>` | Possibly | No | Provides an iterator; does not own resource lifecycles by contract |
| `Stream<T>` | Yes | Yes, via `AutoCloseable` | Must be closed when backed by a resource requiring release |
| `Spliterator<T>` | Possibly | No | Supports splitting and traversal; does not define close |
| Custom `CloseableIterator<E>` | Possibly | Yes | Extended contract defined by the application |

Stream has terminal operations such as `forEach()`, `count()`, or `toList()`, yet terminal operations do not automatically close the stream. If the stream holds resources, the caller must still use try-with-resources or call `close()`.

Similarly, calling `stream.iterator()` does not transfer closing responsibility from the stream to the iterator. The iterator is merely a way to consume stream elements; the stream remains the object that owns the resource.

## 11. Testing Resource Lifecycles

Tests must verify not only that the right elements are returned, but also that resources are closed across different exit paths. You can use `Stream.onClose()` to observe closing without needing to create real files.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;

class StreamBackedIteratorTest {
    @Test
    void closeReleasesUnderlyingStream() {
        AtomicBoolean closed = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1, 2, 3)
            .onClose(() -> closed.set(true));

        try (CloseableIterator<Integer> iterator =
                 new StreamBackedIterator<>(source)) {

            assertEquals(1, iterator.next());
            assertFalse(closed.get());
        }

        assertTrue(closed.get());
    }

    @Test
    void earlyExitStillClosesResource() {
        AtomicBoolean closed = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1, 2, 3, 4)
            .onClose(() -> closed.set(true));

        try (CloseableIterator<Integer> iterator =
                 new StreamBackedIterator<>(source)) {

            assertEquals(1, iterator.next());
            // Simulate break: do not traverse to the end of the source.
        }

        assertTrue(closed.get());
    }

    @Test
    void closeIsIdempotent() {
        AtomicBoolean closeActionRan = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1)
            .onClose(() -> closeActionRan.set(true));

        StreamBackedIterator<Integer> iterator =
            new StreamBackedIterator<>(source);

        iterator.close();
        iterator.close();

        assertTrue(closeActionRan.get());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void tryWithResourcesClosesWhenClientThrows() {
        AtomicBoolean closed = new AtomicBoolean(false);

        Stream<Integer> source = Stream.of(1, 2)
            .onClose(() -> closed.set(true));

        assertThrows(IllegalStateException.class, () -> {
            try (CloseableIterator<Integer> iterator =
                     new StreamBackedIterator<>(source)) {

                iterator.next();
                throw new IllegalStateException("Element processing error");
            }
        });

        assertTrue(closed.get());
    }
}
~~~

These tests confirm:

- Closing the iterator closes the underlying stream.
- Early exit still releases the resource.
- Repeated closing causes no unintended side effects.
- Client exceptions do not prevent try-with-resources from closing the source.
- After closing, the iterator stops supplying data.

For real file or JDBC sources, integration tests can be added to verify that file handles, result sets, and connections are released. However, unit tests with `onClose()` already verify the ownership and wrapper-closing flow.

## 12. Checklist for Designing Resource-Holding Iterators

Before releasing an iterator API for real-world data sources, verify:

1. Does the read-only iterator require external resources?
2. Which object opens and owns the resource?
3. Does the API clearly declare how to close, such as try-with-resources or `CloseableIterator`?
4. Do wrapper iterators borrow the source or own the source; avoid ambiguous ownership.
5. Do early exits via `break`, `return`, or exceptions still close the resource?
6. Is behavior upon exhaustion clearly specified: auto-close or caller-close?
7. Is `close()` safe when called multiple times?
8. Are read errors and close errors propagated or combined in a way that does not lose the primary exception?
9. Is the iterator prevented from being used after the underlying resource has been closed?
10. Do tests cover full traversal, early exit, repeated closing, and exceptions in the client?

Iterator decouples element retrieval from data storage, but the interface itself does not manage resource lifecycles. When the source is a file, stream, or database cursor, keep track of the object that owns the resource and close it within a well-defined scope. A lazy API is truly safe only when both data traversal and resource release have explicit contracts.
