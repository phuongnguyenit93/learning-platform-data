# Early Termination and Client Code Responsibility for Resource Release

Iterator lets client code retrieve one element at a time as needed. With lazy iteration, the next element may be read from a file, database, network, or paginated data source only when `hasNext()` and `next()` are called. This approach saves memory and avoids reading unnecessary data, yet it also means a traversal may be holding external resources while client code processes each element.

A loop can end before the source is exhausted: the user finds the first match, hits a stop condition, returns from a method, or throws an exception. At that point, the resource still needs to be closed. Client code must know who owns the resource, which API provides the close operation, and which scope guarantees that operation is always invoked.

In Java's Iterator pattern, `Iterator` and `Iterable` do not extend `AutoCloseable`. Therefore, breaking out of a loop or ending a `for-each` loop does not automatically close a resource-holding iterator. This lesson explains how to handle early termination, how to use `try-with-resources`, and how to design clear lifecycle contracts for lazy data sources.

## 1. Stopping Traversal Does Not Mean Closing the Source

Consider an iterator reading records from a file or database. Each call to `next()` may fetch another record, while the source iterator holds an open `Reader`, `ResultSet`, cursor, or connection. Client code only needs to find the first matching record:

```java
while (iterator.hasNext()) {
    Record record = iterator.next();
    if (record.matches(criteria)) {
        process(record);
        break;
    }
}
```

`break` only terminates the loop. It does not invoke a `close()` method on `iterator`, because the `Iterator` type defines no such method. Other ways of exiting share the same problem without a dedicated resource management mechanism:

- `return` exits the method while unread elements remain.
- An exception occurs in `hasNext()`, `next()`, or element processing.
- The user consumes only the first few elements and abandons the traversal.
- A conditional branch skips the iterator before the source is exhausted.

If closing waits until the source runs out, an early-terminating traversal can hold file descriptors, cursors, connections, or buffers longer than necessary. If client code forgets to release resources, later traversals may fail to open additional resources or the system may keep unnecessary connections open.

Distinguish three events:

1. **Stopping consumption:** client code requests no more elements.
2. **Source exhaustion:** the iterator has determined no elements remain to return.
3. **Closing resources:** external resources are released according to the API's contract.

All three events can happen together when traversing a self-closing source to the end, but never assume they are always simultaneous. In particular, stopping consumption early does not prove that the source is exhausted or that resources have been closed.

## 2. Clearly Define Resource Ownership

Before writing a loop, determine which party is responsible for closing the resource. A straightforward rule is: the party that opens or receives ownership of a resource must ensure it is closed; if a method transfers ownership to the caller, the contract must state so explicitly.

| How the API Provides Data | Responsibility Typically Belongs To |
|---|---|
| Method opens and fully consumes the source internally | That method |
| Method returns a `Stream` or a closeable iterator | Caller receives ownership and must close |
| Method accepts a caller-created `Stream` | Typically the caller still owns the stream; contract must state if the method takes ownership |
| Iterator traversing an in-memory collection holding no external resources | Usually no close operation needed |

Do not force users to guess ownership from a method name or from the fact that data is read lazily. API documentation must answer: which resources are opened, who must close them, via which method, whether they auto-close upon exhaustion, and whether calling close multiple times is safe.

If an API returns a plain iterator that silently holds a file or connection, users have no standard way to release the resource. When designing such data sources, represent closeability right in the return type or return a scope-managing object.

## 3. Use `AutoCloseable` for Resource-Holding Iterators

Java provides `AutoCloseable` to represent an object that can be closed. You can define a dedicated contract for iterators that need to release resources:

```java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<T>
        extends Iterator<T>, AutoCloseable {
    @Override
    void close() throws IOException;
}
```

`CloseableIterator` preserves the familiar sequential traversal of `Iterator`, while explicitly declaring that the user is responsible for calling `close()`. This return type enables `try-with-resources`:

```java
try (CloseableIterator<Record> records = repository.openRecords()) {
    while (records.hasNext()) {
        Record record = records.next();
        if (record.matches(criteria)) {
            process(record);
            break;
        }
    }
}
```

When control flow leaves the `try` block, Java invokes `close()` even if the loop ended via `break`, a method `return`, or an exception. This is the key point: the `try` scope surrounds the entire duration during which client code can read the iterator.

The following implementation example illustrates closing the underlying resource exactly once. `source` represents an iterator reading lazily from the source; data-mapping details depend on the source type:

```java
import java.io.IOException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ResourceIterator<T> implements CloseableIterator<T> {
    private final Iterator<T> source;
    private final AutoCloseable resource;
    private boolean closed;

    public ResourceIterator(Iterator<T> source, AutoCloseable resource) {
        this.source = Objects.requireNonNull(source, "source");
        this.resource = Objects.requireNonNull(resource, "resource");
    }

    @Override
    public boolean hasNext() {
        return !closed && source.hasNext();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return source.next();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;
        try {
            resource.close();
        } catch (IOException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new IOException("Could not close the iterator resource", exception);
        }
    }
}
```

This example focuses on closed state and iterator forwarding; in a real implementation, the source-owning class must ensure `source` does not continue accessing the resource after closing. If `hasNext()` or `next()` can raise read errors, define how errors are propagated—typically using `UncheckedIOException` when checked exceptions cannot be added to `Iterator` signatures.

`close()` is designed to be idempotent: calling it once or multiple times closes the underlying resource only once. This property is useful when multiple control paths might want to clean up. Still, the contract must clearly define the state of `hasNext()` and `next()` after closing; the example above treats a closed iterator as having no remaining elements.

Do not add `close()` to an iterator that merely wraps an in-memory collection if there are no resources to release. A closeable type is useful when it expresses real responsibility and makes the lifecycle visible to users.

## 4. Using a Lazy `Stream` While Still Closing on Time

Java Stream is an important example of a lazy data source with a resource lifecycle. `Stream<T>` extends `AutoCloseable`. Intermediate operations like `filter()` and short-circuiting terminal operations like `findFirst()` may process only part of the source. However, finishing the traversal operation does not automatically invoke `close()` on the stream.

With `Files.lines()`, the stream reads file contents lazily and must be closed to release file resources. Keep the stream inside `try-with-resources`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

Path path = Path.of("server.log");

try (Stream<String> lines = Files.lines(path)) {
    Optional<String> firstError = lines
            .filter(line -> line.contains("ERROR"))
            .findFirst();

    firstError.ifPresent(System.out::println);
}
```

`findFirst()` stops as soon as it finds the first match. Then, when the `try` block exits, `Stream.close()` is called and the file-reading resource is released. If no matching line is found, the stream is also closed when the block ends.

You can obtain an iterator from a stream, but you must keep its owning stream inside the `try` scope:

```java
try (Stream<String> lines = Files.lines(path)) {
    Iterator<String> iterator = lines.iterator();

    while (iterator.hasNext()) {
        String line = iterator.next();
        if (line.contains("FATAL")) {
            report(line);
            break;
        }
    }
}
```

`iterator` here does not close the stream on its own. The stream is still closed by `try-with-resources`. Avoid obtaining an iterator and discarding the reference to the original stream, because the iterator user no longer holds the object providing the close operation.

Handlers registered via `Stream.onClose()` also run only when the stream is closed. Terminal operations such as `count()`, `findFirst()`, or `forEach()` do not replace closing the stream. Therefore, for streams owning resources, place the entire pipeline and consuming operations inside a resource-managing scope.

## 5. What `for-each` and `break` Do Not Do

The `for-each` syntax is convenient because it uses `Iterable` to get an iterator and call `hasNext()`/`next()`:

```java
for (Record record : records) {
    if (record.matches(criteria)) {
        process(record);
        break;
    }
}
```

However, `Iterable` does not extend `AutoCloseable`, and the `for-each` construct has no rule that automatically invokes `close()` on the iterator. Even if the concrete iterator object has a `close()` method, the loop will not call it automatically. If `records` opens a resource when creating an iterator, users need an explicit lifecycle management API or a closeable iterator inside `try-with-resources`.

Similarly, short-circuiting operations in Stream only control how many elements are consumed. They do not replace the responsibility of closing the stream. Keep two separate questions in mind when reading code: "When do we stop taking elements?" and "Where is the resource closed?".

## 6. Handling Exceptions During Closing

`try-with-resources` also helps handle cases where both the body and the close operation raise exceptions. If the `try` body throws an exception and `close()` also fails, the exception from the body is kept as the primary exception; the error during closing is attached as a suppressed exception. If the body finishes normally but `close()` fails, the closing error is propagated to the caller.

Example:

```java
try (CloseableIterator<Record> records = repository.openRecords()) {
    while (records.hasNext()) {
        Record record = records.next();
        process(record); // May throw an exception.
        if (shouldStop(record)) {
            break;
        }
    }
} catch (IOException exception) {
    logReadOrCloseFailure(exception);
    throw exception;
}
```

Do not silently swallow closing exceptions. Such errors may indicate that a file descriptor, cursor, or connection was not released as expected. If you need to inspect suppressed exceptions for diagnostics, you can read `getSuppressed()` on the primary exception.

When `AutoCloseable` cannot be used, `try/finally` can ensure cleanup. However, take care that errors in `finally` do not mask the original error. For APIs supporting `AutoCloseable`, `try-with-resources` is usually the clearer and safer choice.

## 7. API Design and Lifecycle Contracts

An API supplying lazy data should clarify the following points in its documentation:

| Contract Topic | Question to Answer |
|---|---|
| Ownership | Does the caller take ownership of the resource or only borrow data? |
| Open timing | Is the resource opened when calling the method, obtaining the iterator, or on first read? |
| Close timing | Does it auto-close on exhaustion? Must users close it on early exit? |
| How to close | Call `close()` on the iterator, stream, or another management object? |
| Repeated close | Is `close()` idempotent? |
| Post-close state | Does `hasNext()` return `false`, or do subsequent operations throw an exception? |
| Errors | Are read and close errors propagated as checked or unchecked exceptions? |
| Multiple traversals | Does each iterator get its own resource or share a resource? |

Several guidelines to make the API easy to use:

- Use a return type that expresses closeability if the iterator holds external resources.
- Create recognizable ownership boundaries, such as `openIterator()` returning `CloseableIterator` or `openStream()` returning `Stream`.
- Let callers close resources in the same scope where they consume the data.
- Make `close()` safe when called repeatedly and release all resources owned by the object.
- Do not depend on the garbage collector to close files, sockets, or connections. Collection timing is indeterminate and is not a lifecycle contract.
- Avoid returning an iterator detached from its resource-owning object if the caller has no way to access that object to close it.
- If a method consumes the source completely on its own, the method should manage closing internally rather than pushing hidden responsibilities onto the caller.

With nested sources, declare multiple resources in the same `try-with-resources` statement. Java closes them in reverse order of declaration. For example, if a routine opens a connection, statement, and then result set, the result set resource is closed first, followed by the statement, and finally the connection. This preserves dependency ordering among resources.

## 8. Testing Early Termination and Resource Release

Testing a resource-backed iterator must verify both traversal results and lifecycle behavior. You can use a fake resource with a `closeCount` counter to check close counts without opening real files or connections.

| Scenario | What to Verify |
|---|---|
| Exhausting the source | Resource is closed according to the published contract |
| Stopping via `break` | `close()` is still invoked upon exiting `try-with-resources` |
| `return` from method | Resource is closed before the method returns |
| Element processing throws exception | Resource is still closed and original exception is preserved |
| `hasNext()` or `next()` throws error | Resource management block still closes the object |
| Calling `close()` multiple times | Underlying resource is not double-closed unexpectedly |
| Closing resource raises an error | Close error is propagated or recorded per contract |
| Empty source | No resource leak even though no elements are returned |
| Getting iterator from stream and stopping early | Stream owning the iterator is still closed |
| Traversing multiple iterators | Each iterator closes the exact resource it owns |

An important test is stopping right on the first element and verifying the resource is closed after the `try` block finishes. This test catches bugs that tests traversing to the end often miss. You should also test exceptions inside processing to ensure cleanup does not depend on the loop completing normally.

## 9. Safe Usage Workflow

When working with a lazy data source, follow this sequence:

1. Check the return type and documentation to see whether the source holds external resources.
2. Determine clearly whether the caller owns the resource and must close it.
3. If the object supports `AutoCloseable`, declare it in `try-with-resources` before starting traversal.
4. Traverse and stop early based on business conditions; let the `try` scope handle closing regardless of whether exit happens via `break`, `return`, or an exception.
5. Handle read and close errors per the contract, preserving suppressed exception details when needed.
6. Test the early-termination path, error path, and full-traversal path with a resource whose close count can be observed.

Iterator decouples client code from storage structures and enables reading data on demand. When the data source holds external resources, laziness also extends the resource's lifetime across multiple calls. Client code must pair stopping conditions with an explicit resource management scope so every traversal terminates cleanly, even when taking only one element or encountering an error midway.
