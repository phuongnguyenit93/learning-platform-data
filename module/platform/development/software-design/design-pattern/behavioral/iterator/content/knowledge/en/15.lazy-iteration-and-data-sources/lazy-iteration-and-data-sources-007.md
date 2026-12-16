# Designing Closeable Sources When Iterating Over Files or External Connections

When iterating over an array or list in memory, an iterator typically only needs to track the current position. However, when data comes from a file, database, or network connection, the iterator may be holding an operating system or server resource. If the user stops the loop early without the resource being closed, the program may hold file handles, cursors, or connections longer than necessary.

This lesson applies the Iterator pattern to lazily read data sources with an explicit lifecycle. We will design a closeable iterator, use it with files, examine how to apply the same principles to external connections, and identify edge cases to test.

## 1. Why Does an Iterator Need to Support Closing?

Java's fundamental **Iterator** contract has two main operations:

- **hasNext()** reports whether an element remains to be read.
- **next()** returns the next element.

This contract has no resource-closing method. That is fine for in-memory collections, but insufficient for a stateful source such as:

- **Files:** an open BufferedReader or InputStream.
- **Databases:** Connection, PreparedStatement, and ResultSet.
- **HTTP or remote storage systems:** response body, data stream, or paginated cursor.

A lazily reading iterator usually fetches data when the caller invokes hasNext() or next(), instead of loading all data upfront. This reduces memory usage and allows processing to start early, but it extends the lifetime of the source resource.

Consider a loop that stops as soon as the needed record is found:

~~~java
while (iterator.hasNext()) {
    Record record = iterator.next();
    if (record.matchesTarget()) {
        break;
    }
}
~~~

If the iterator only closes the resource upon reaching the end of the source, the break branch bypasses the closing step. Therefore, the design must support both moments: auto-closing when read to the end and allowing the caller to close on early termination.

## 2. Extending the Contract to CloseableIterator

We can combine Iterator with AutoCloseable:

~~~java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<T>
        extends Iterator<T>, AutoCloseable {

    @Override
    void close() throws IOException;
}
~~~

CloseableIterator can still be used like a normal Iterator, while also being usable inside a try-with-resources block. The close() method uses IOException to represent file resource closing errors. An adapter for another resource type can translate its specific errors into an appropriate runtime exception or design a dedicated closing contract.

There is an important difference in the Iterator API: hasNext() and next() do not declare checked exceptions. Therefore, if an internal read operation encounters an IOException, the implementation usually has to close the source and convert the error into an UncheckedIOException. Document this convention clearly in the API documentation so callers know how read errors are propagated.

An iterator with resources should have a single clear owner. Normally, each CloseableIterator owns the resource it opens and is responsible for closing that resource. Do not allow multiple iterators to close the same reader or ResultSet without explicit lifecycle-sharing rules.

## 3. Implementing a Base Class for State Management

The following base class manages the next element, closed state, and resource release. Subclasses only need to implement how to retrieve one element and how to release the source.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.NoSuchElementException;

public abstract class AbstractCloseableIterator<T>
        implements CloseableIterator<T> {

    private T nextValue;
    private boolean ready;
    private boolean closed;

    // Sets the next element and returns true when data remains.
    protected abstract boolean computeNext() throws IOException;

    // Releases resources owned by the subclass.
    protected abstract void release() throws IOException;

    protected final void emit(T value) {
        nextValue = value;
    }

    @Override
    public final boolean hasNext() {
        if (ready) {
            return true;
        }
        if (closed) {
            return false;
        }

        try {
            if (!computeNext()) {
                close();
                return false;
            }
            ready = true;
            return true;
        } catch (IOException failure) {
            closeAfterFailure(failure);
            throw new UncheckedIOException(failure);
        } catch (RuntimeException | Error failure) {
            closeAfterFailure(failure);
            throw failure;
        }
    }

    private void closeAfterFailure(Throwable failure) {
        try {
            close();
        } catch (IOException | RuntimeException | Error closeFailure) {
            failure.addSuppressed(closeFailure);
        }
    }

    @Override
    public final T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        ready = false;
        T value = nextValue;
        nextValue = null;
        return value;
    }

    @Override
    public final void close() throws IOException {
        if (closed) {
            return;
        }

        // Mark closed before releasing so a subsequent close does not release
        // the same resource a second time, even if release throws an exception.
        closed = true;
        ready = false;
        nextValue = null;
        release();
    }
}
~~~

The base class makes several notable design decisions:

1. **Read ahead at most one element.** computeNext() is only called when no element is waiting. Calling hasNext() multiple times consecutively does not cause the iterator to skip data.
2. **Separate state from value.** The ready variable indicates whether an element is waiting, so the source can still return null if the data contract allows it.
3. **Close at end of source.** When computeNext() reports no more data, the base class calls close().
4. **Close on read error.** If the read operation throws an error, the base class attempts to release the resource. Any error raised while closing is preserved as a suppressed exception so the original error is not masked.
5. **Safe repeated closing.** close() calls release() only once. The closed state is updated before releasing so subsequent calls do not double-close the resource.

This base class does not synchronize state. Treat the iterator as an object used sequentially by a single thread, unless the implementation adds synchronization and has an explicit contract for concurrent reads from multiple threads.

## 4. Applying to a File Source

The following example reads UTF-8 lines from a file. The file is opened when the iterator is created; its contents are read line by line when requested by the caller. This is lazy data reading, even though opening the resource happens right at iterator creation time.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileLineIterator
        extends AbstractCloseableIterator<String> {

    private final BufferedReader reader;

    public FileLineIterator(Path path) throws IOException {
        this.reader = Files.newBufferedReader(
                path, StandardCharsets.UTF_8);
    }

    @Override
    protected boolean computeNext() throws IOException {
        String line = reader.readLine();
        if (line == null) {
            return false;
        }

        emit(line);
        return true;
    }

    @Override
    protected void release() throws IOException {
        reader.close();
    }
}
~~~

The caller should use try-with-resources:

~~~java
Path path = Path.of("data", "records.txt");

try (CloseableIterator<String> lines =
             new FileLineIterator(path)) {
    while (lines.hasNext()) {
        String line = lines.next();

        if (line.startsWith("STOP,")) {
            break;
        }

        process(line);
    }
}
~~~

When reading to the end of the file, hasNext() automatically closes the reader. If the loop breaks, returns, or throws an exception, try-with-resources still calls close(). Closing twice is safe because close() is idempotent. If the iterator is created but never read from, the try block still closes the reader upon exit.

Do not rely solely on the iterator auto-closing at EOF: the caller may stop early or not traverse the whole source. Also do not rely on the garbage collector to close file handles; collection timing is not guaranteed.

## 5. Applying to Database Connections and External Sources

With JDBC, a single traversal can own the entire chain of resources:

~~~text
DataSource
   |
   +-- Connection
          |
          +-- PreparedStatement
                 |
                 +-- ResultSet
~~~

If building a QueryIterator to wrap ResultSet, the implementation typically performs the following:

- Upon initialization, open Connection, create PreparedStatement, and execute the query.
- In computeNext(), call ResultSet.next() to fetch at most one row, map that row into a domain object, and emit the object.
- When rows are exhausted, on read error, or when the caller closes early, release ResultSet, PreparedStatement, and Connection.
- Close in reverse order of creation: ResultSet first, PreparedStatement next, Connection last.

The consumer-side API can keep traversal simple:

~~~java
try (CloseableIterator<Customer> customers =
             customerQuery.openActiveCustomers()) {
    while (customers.hasNext()) {
        Customer customer = customers.next();
        process(customer);
    }
}
~~~

The iterator must clearly own the JDBC resources it opens. If multiple resources need closing, the implementation must attempt to close all of them even if one close() operation fails; it can keep the first error and attach subsequent closing errors via addSuppressed(). Avoid silently ignoring closing errors as that makes connection leaks hard to detect.

If wrapping JDBC in an Iterator is not necessary, a direct try-with-resources loop is usually easier to understand and less stateful:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select id, name from customer");
     ResultSet rows = statement.executeQuery()) {

    while (rows.next()) {
        Customer customer = new Customer(
                rows.getLong("id"),
                rows.getString("name"));
        process(customer);
    }
}
~~~

With HTTP or object storage, the same principle applies to response bodies and streams: the iterator owns the stream, reads one chunk of data on demand, and closes when data is exhausted, on error, and when the caller stops early. Check library documentation to know who owns the response and who is responsible for closing it; do not close a resource managed by another component if the contract does not transfer ownership to the iterator.

## 6. When to Use Stream Instead of CloseableIterator?

Java provides a built-in option for many lazy-reading scenarios. Files.lines() returns a Stream<String>, and this stream is closeable:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.stream.Stream;

try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> line.contains("ACTIVE"))
         .limit(100)
         .forEach(this::process);
}
~~~

Stream supports declarative processing and operations such as filter(), map(), or limit(). However, an early-terminating operation like limit() does not automatically replace the responsibility of closing the stream. Place resource-holding streams in try-with-resources to ensure release.

Choose CloseableIterator when the API needs direct compatibility with Iterator, needs explicit step-by-step control over hasNext()/next(), or needs an adapter for an existing traversal API. Choose Stream when a data processing pipeline is the more natural expression. In both cases, resource lifecycles must be explicit at the call site.

## 7. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing only upon hitting EOF | Early termination leaks resources | Allow calling close() and use try-with-resources |
| Reading further on every hasNext() | Calling hasNext() twice can skip elements | Cache one element using a ready state |
| Using null to indicate end of data | Cannot distinguish EOF from valid null elements | Use a boolean or separate state sentinel |
| close() releases multiple times | May cause errors or side effects when closing resources | Make close() idempotent |
| Close error masks read error | Loses the original root cause | Preserve close error via suppressed exception |
| Sharing one iterator across threads | State and read position can race | Document that iterator is not thread-safe or design synchronization |
| Opening source without defining owner | Unclear which component must close | Clearly specify whether iterator owns or merely borrows the resource |

One distinction to note is **lazy reading** versus **lazy resource opening**. FileLineIterator above opens the file in its constructor but reads lines only when needed. If the requirement is not to open the file or connection until the first hasNext() call, store a source-opening factory and perform the opening on the first read. In that case, source-opening errors also surface in hasNext() and must be translated and cleaned up following the same rules.

## 8. Testing Lifecycle and Edge Cases

Testing resource-holding iterators requires observing both returned data and the number of releases. You can use a fake reader or a test subclass with a counter tracking how many times release() is called.

| Case | What to Verify |
|---|---|
| Empty source | hasNext() returns false and resource is closed |
| Single-element source | Repeated hasNext() still returns true; next() returns the right element |
| Read to exhaustion | Iterator auto-closes exactly once |
| Early termination | try-with-resources closes iterator even before reaching EOF |
| Close before first read | Resource is still released and iterator returns no further elements |
| Calling close() multiple times | release() is called only once |
| Calling next() after exhaustion or close | Throws NoSuchElementException |
| Source throws IOException on read | Iterator closes source and propagates UncheckedIOException |
| Closing source also throws error | Close error is attached to the original error as a suppressed exception |
| Element has null value | Ready state still distinguishes the element from the exhausted state |

For JDBC or HTTP adapters, add tests verifying that every resource in the chain is closed on full read, early termination, and when a read step fails. Check closing order as well if resources depend on one another.

When reviewing an implementation, ask yourself:

1. At what point is the resource opened: at iterator creation time or when reading the first element?
2. Which component owns and is responsible for closing the resource?
3. What happens on exhaustion, early termination, multiple closes, or errors?
4. Does hasNext() prefetch exactly one element and preserve the result across repeated calls?
5. Can callers use try-with-resources without knowing the source's internal structure?

A good Iterator source hides how data is stored or transmitted, but it does not hide resource management responsibilities. When the closing contract is designed clearly, consumers still traverse sequentially via Iterator while file handles, cursors, and external connections are released on time.
