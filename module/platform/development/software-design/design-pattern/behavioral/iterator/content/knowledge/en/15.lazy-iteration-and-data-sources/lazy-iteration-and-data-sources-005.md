# Error Policies, Cancellation, and Avoiding Repeated Side Effects

## Learning Objectives

After this lesson, you will be able to:

- Explain when errors surface in a lazily evaluated iterator.
- Design `hasNext()` so it can be called repeatedly without skipping or double-reading elements.
- Choose a policy to stop, skip, record, or retry when a data source encounters errors.
- Manage resources and cancel traversal early using a closeable iterator.
- Distinguish reading an element from processing and acknowledging its side effects.
- Avoid repeated writes, sends, or executions when a client retries a processing step.
- Test read failures, source exhaustion, early cancellation, and repeated iterator calls.

## Characteristics of Lazy Iteration

A lazy iterator only fetches or computes elements when the client requests them. Creating the iterator usually does not read the entire source yet. Work may occur in `hasNext()`, in `next()`, or in a transformation layer such as filtering and mapping.

For example, an iterator reading a file line by line may only open the file when created, then read each line as the client calls `hasNext()` or `next()`. A filtering pipeline may have to read multiple source elements before finding the first element that satisfies the condition.

Lazy evaluation offers several benefits:

- No need to hold the entire dataset in memory.
- Ability to stop early once the needed result is found.
- Ability to handle large sources or sources without a known size upfront.
- Ability to compose filtering, mapping, and element-limiting steps.

In return, errors and side effects may appear later. A successful call to create the iterator does not guarantee that the data source is readable. Network, file, parse, or query errors may surface only on the first traversal step or on an element in the middle of the source.

## Where Do Errors Appear in the Iterator Lifecycle?

A lazy data source typically has the following stages:

1. **Create source or iterator:** validate arguments, open a file, create a cursor, or establish a connection.
2. **Check for the next element:** may read data ahead to determine whether elements remain.
3. **Retrieve the element:** return prefetched data or perform a new read.
4. **Transform the element:** parse, filter, map, or validate business rules.
5. **Finish or cancel:** release the file, cursor, socket, or related resources.

Errors can occur at any stage. For example:

| Stage | Error Examples | Where Client May Receive the Error |
|---|---|---|
| Source creation | Path does not exist, missing read permission | Factory or constructor |
| Lookahead in `hasNext()` | Corrupted file, closed socket, timeout | `hasNext()` |
| Read in `next()` | Source raises an error while fetching a record | `next()` |
| Transformation | Malformed data, predicate or mapper throws an exception | `hasNext()` or `next()`, depending on the pipeline |
| Client processing | Writing to database or calling a service fails | Processing code after `next()` |
| Closing source | Closing file or cursor fails | `close()` or `finally` block |

Therefore, the client must place error handling around the entire loop. Catching errors only where the iterator is created is not sufficient.

## Key Contract of hasNext() and next()

An iterator must uphold the following rules:

- `hasNext()` returns `true` when another element can be retrieved without losing that element.
- Calling `hasNext()` multiple times consecutively must not skip elements or alter the logical outcome of traversal.
- `next()` returns the next element exactly once.
- When data is exhausted, `next()` throws `NoSuchElementException`.
- Source errors must be represented as errors, not by using `null` to imitate an end state.

With lazy sources, `hasNext()` often needs to read one element ahead to know whether the source still has data. The iterator must store that element in a buffer. Once the buffer holds data, subsequent calls to `hasNext()` only check buffer state without reading the source again.

```mermaid
stateDiagram-v2
    [*] --> EMPTY
    EMPTY --> BUFFERED: hasNext reads an element
    BUFFERED --> BUFFERED: hasNext called again
    BUFFERED --> EMPTY: next takes element
    EMPTY --> EXHAUSTED: hasNext hits EOF
    EMPTY --> FAILED: read operation fails
    BUFFERED --> CLOSED: close
    EMPTY --> CLOSED: close
    EXHAUSTED --> [*]
    CLOSED --> [*]
    FAILED --> [*]
```

The diagram shows common states. Real-world implementations may include additional states such as `CLOSING`, but they must clearly define when the iterator is still readable and when resources have been released.

## Distinguishing End of Data, Errors, and Cancellation

These three situations have distinct meanings:

| Situation | Meaning | Appropriate Representation |
|---|---|---|
| End of data (EOF) | Source completed normally | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| Read or transformation error | Cannot continue per source contract | Throw an exception, often an unchecked exception wrapping an I/O error |
| Cancel or close | Client no longer wants to continue | Call `close()` or a dedicated cancel API; iterator enters closed state |

Do not turn read errors into `hasNext() == false`. Doing so makes the client think the source ended normally and may drop data. Nor should you return `null` to represent EOF if `null` can be a valid element.

An API should publish its post-error state. A safe option is recording the first error and rethrowing it on subsequent calls. This prevents the client from accidentally continuing on a source in an indeterminate state.

## Error Handling Policies

No single error policy suits every source. Choose based on data semantics and recoverability.

| Policy | Behavior | Suitable When | Risk |
|---|---|---|---|
| Fail-fast | Stop traversal and propagate error to client | Bad data makes the result untrustworthy | One bad record stops the entire batch |
| Skip with logging | Skip failed record, log it or record in an error list | Records are independent and remaining ones can be processed | May silently lose data if errors are not monitored |
| Collect errors | Continue processing and return results alongside per-record errors | Imports or data validation needing multiple errors reported | Requires more memory and a more complex result API |
| Bounded retry | Retry transient errors up to a set count and wait duration | Timeouts or recoverable service errors | May repeat side effects if operation is not idempotent |
| Dead-letter | Route unprocessable records to a quarantine stream | Message processing or large batch systems | Requires separate monitoring and reprocessing workflows |

### Retryable Errors vs. Non-Retryable Errors

Transient errors such as timeouts, brief connection drops, or rate limits can be retried if the source supports it. Data errors such as missing required fields, invalid formatting, or business rule violations usually do not resolve themselves on retry.

Before retrying, answer:

1. Is the error likely transient or permanent?
2. Could the operation prior to the error have already been executed on the source side?
3. Can duplicate requests be identified using an idempotency key?
4. What are the maximum attempt count and total wait time?
5. When attempts are exhausted, should the record halt processing, be skipped and logged, or be routed to dead-letter?

Do not retry infinitely inside `hasNext()` or `next()`. That can hang an iterator call for a very long time, hide errors, and prevent the client from cancelling traversal in time.

### Checked Exceptions in Iterator

`Iterator<E>.hasNext()` and `next()` do not declare checked exceptions. If the source can raise `IOException`, a common option is wrapping the error in `UncheckedIOException`:

```java
try {
    while (iterator.hasNext()) {
        String value = iterator.next();
        process(value);
    }
} catch (UncheckedIOException ex) {
    reportReadFailure(ex.getCause());
}
```

If the API needs to force clients to handle checked exceptions, you can define a separate abstraction, such as `CheckedIterator<E, X extends Exception>` where `hasNext()` and `next()` declare `throws X`. This is clearer than hiding the error in a field and only providing an auxiliary error-getter method.

## Avoiding Repeated Side Effects in hasNext()

`hasNext()` can be called multiple times before a single `next()`. Therefore, do not place business side effects such as database writes, sending emails, incrementing balances, or emitting messages inside `hasNext()`.

A filtering iterator may need to call a predicate inside `hasNext()` to find the next matching element. That predicate should be pure or at least have no observable side effects. If a predicate writes logs, sends messages, or increments business counters, repeated calls to `hasNext()` can create unpredictable behavior.

The proper look-ahead pattern computes once and caches the result:

```java
final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<E> source;
    private final Predicate<? super E> predicate;
    private boolean ready;
    private boolean finished;
    private E nextValue;
    private RuntimeException failure;

    FilteringIterator(Iterator<E> source, Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    @Override
    public boolean hasNext() {
        if (failure != null) {
            throw failure;
        }
        if (ready) {
            return true;
        }
        if (finished) {
            return false;
        }

        try {
            while (source.hasNext()) {
                E candidate = source.next();
                if (predicate.test(candidate)) {
                    nextValue = candidate;
                    ready = true;
                    return true;
                }
            }
            finished = true;
            return false;
        } catch (RuntimeException ex) {
            failure = ex;
            throw ex;
        }
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        E result = nextValue;
        nextValue = null;
        ready = false;
        return result;
    }
}
```

In the example, `hasNext()` calls the predicate for each candidate only once. When a matching element is found, it stores it in `nextValue` and sets `ready = true`. Subsequent calls to `hasNext()` return `true` without reading the source or calling the predicate again. If the predicate throws a `RuntimeException`, the iterator saves the error and rethrows it on later calls.

The example using `Predicate` and `Objects` requires these imports:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;
```

This filtering iterator does not close the source. If the source holds resources, the wrapper must forward close ownership through a closeable abstraction, or the client must manage the source externally.

## Separating Data Retrieval from Side-Effect Processing

The iterator should be responsible for supplying elements according to order and contract. Business side effects should reside in the client processing each element:

```java
while (iterator.hasNext()) {
    Record record = iterator.next();
    validate(record);
    repository.save(record);
}
```

If `repository.save(record)` fails after `next()` has returned the record, the iterator has usually already advanced to the next element. Calling `next()` again will not automatically return the previous record. This is expected iterator behavior: it cannot know whether the client successfully committed side effects.

If retrying record processing is needed, the client must hold onto the current record and retry that exact record, or use a source with checkpoints/acknowledgements. Never assume an iterator provides an exactly-once guarantee.

### Why Does Iterator Not Guarantee Exactly-Once?

An iterator only defines sequential element retrieval. It does not manage database transactions, message delivery state, or source checkpoints. Several situations can occur:

- Read a record successfully, then the application crashes before writing the result: the record may be read again on the next run.
- Write the result successfully, then the application crashes before saving the checkpoint: the record may be processed again.
- Save the checkpoint before writing the result: a write failure may cause the record to be skipped on the next run.

To reduce duplicate side effects, one or more mechanisms are typically needed:

- **Idempotency key:** each operation has a stable identifier; repeated processing with the same key produces no additional effect.
- **Unique constraint:** the database rejects business records with duplicate keys.
- **Transaction:** update the result and checkpoint within the same transaction when both are supported by the same system.
- **Transactional outbox/inbox:** store send intent and processing state alongside business data, then dispatch or acknowledge under control.
- **Explicit acknowledgement:** acknowledge a message only after processing succeeds.

An iterator can support sequential reading, but delivery and acknowledgement semantics must be defined by the source or processing layer.

## Retrying Without Repeating Side Effects

Suppose each record has a stable `recordId`. The client can use that ID as an idempotency key:

```java
while (iterator.hasNext()) {
    Record record = iterator.next();
    String key = record.id();

    retryWithLimit(() ->
            repository.saveIfAbsent(key, record)
    );
}
```

`saveIfAbsent` is a hypothetical API with atomic guarantees at the storage layer: if the same key has already been saved, a subsequent call does not create a duplicate record. Merely wrapping a regular `save` in a retry loop does not make the operation idempotent.

Retries should have limits and backoff:

```java
static <T> T retryWithLimit(
        Callable<T> operation,
        int maxAttempts,
        Duration initialDelay,
        Duration maxDelay) throws Exception {
    if (maxAttempts < 1) {
        throw new IllegalArgumentException("maxAttempts must be positive");
    }
    Objects.requireNonNull(operation, "operation");
    Objects.requireNonNull(initialDelay, "initialDelay");
    Objects.requireNonNull(maxDelay, "maxDelay");
    if (initialDelay.isNegative() || initialDelay.isZero()
            || maxDelay.isNegative() || maxDelay.isZero()) {
        throw new IllegalArgumentException("Both delays must be positive");
    }
    if (initialDelay.compareTo(maxDelay) > 0) {
        throw new IllegalArgumentException("initialDelay must not exceed maxDelay");
    }

    Duration delay = initialDelay;
    for (int attempt = 1; ; attempt++) {
        try {
            return operation.call();
        } catch (TransientServiceException ex) {
            if (attempt >= maxAttempts) {
                throw ex;
            }
            try {
                TimeUnit.NANOSECONDS.sleep(delay.toNanos());
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            }
            try {
                delay = delay.multipliedBy(2);
            } catch (ArithmeticException overflow) {
                delay = maxDelay;
            }
            if (delay.compareTo(maxDelay) > 0) {
                delay = maxDelay;
            }
        }
    }
}
```

The example using `Callable`, `Duration`, and `Objects` needs the following imports; `TransientServiceException` is an application-defined domain exception:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;
```

The example illustrates retrying transient errors. Real applications need a maximum delay cap, jitter to avoid multiple clients retrying at the exact same time, and explicit selection of retryable error types. Do not retry validation errors or permanent configuration errors.

Note: when `Thread.sleep` is interrupted, restore the interrupt flag via `Thread.currentThread().interrupt()` before propagating the error. Do not swallow interrupts because they may be cancellation signals from the client or executor.

## Cancelling Traversal and Resource Management

`Iterator<E>` has no `close()` method. The `for-each` syntax also does not automatically close an iterator when a loop terminates early via `break` or when processing throws an exception.

If an iterator holds a file, socket, database cursor, or HTTP response body, a clear lifecycle API is needed. One option is extending `Iterator<E>` with `AutoCloseable`:

```java
import java.io.IOException;
import java.util.Iterator;

public interface CloseableIterator<E> extends Iterator<E>, AutoCloseable {
    @Override
    void close() throws IOException;
}
```

The client can use `try-with-resources`:

```java
try (CloseableIterator<String> lines = LineIterator.open(path)) {
    while (lines.hasNext()) {
        String line = lines.next();
        if (line.equals("STOP")) {
            break;
        }
        process(line);
    }
}
```

When `break` occurs, `close()` is still called. If processing an element throws an exception, Java still closes the resource; any exception from `close()` is handled according to try-with-resources suppressed exception rules.

Do not write:

```java
for (String line : lineIterator) {
    if (shouldStop(line)) {
        break;
    }
}
```

assuming that the `for-each` loop will automatically call `lineIterator.close()`. It provides no such guarantee.

### Cancellation Differs from Exhaustion

When the client calls `close()`, the iterator is no longer asked to provide elements. The API must define post-close behavior. A convenient choice is:

- `close()` can be called multiple times (idempotent).
- After closing, `hasNext()` returns `false`.
- Calling `next()` after closing throws `NoSuchElementException`.
- The underlying resource is closed at most once.

Another API might throw `IllegalStateException` on calls after closing. Whichever approach is chosen, document it clearly and test it consistently.

## Example: LineIterator for Lazy File Reading and Closing

The following example reads a file line by line in UTF-8. `hasNext()` prefetches one line if the buffer is empty. The read line is retained, so calling `hasNext()` multiple times does not read additional data. On EOF, the reader closes itself. If the client stops early, `try-with-resources` calls `close()`.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.NoSuchElementException;

public final class LineIterator implements CloseableIterator<String> {
    private enum State {
        OPEN,
        EXHAUSTED,
        CLOSED,
        FAILED
    }

    private final BufferedReader reader;
    private State state = State.OPEN;
    private boolean buffered;
    private boolean readerClosed;
    private String nextLine;
    private UncheckedIOException failure;

    LineIterator(BufferedReader reader) {
        this.reader = reader;
    }

    public static LineIterator open(Path path) throws IOException {
        return new LineIterator(Files.newBufferedReader(path, StandardCharsets.UTF_8));
    }

    @Override
    public boolean hasNext() {
        if (state == State.FAILED) {
            throw failure;
        }
        if (state == State.CLOSED || state == State.EXHAUSTED) {
            return false;
        }
        if (buffered) {
            return true;
        }

        try {
            nextLine = reader.readLine();
        } catch (IOException ex) {
            state = State.FAILED;
            failure = new UncheckedIOException("Cannot read next line", ex);
            try {
                closeReader();
            } catch (IOException closeError) {
                ex.addSuppressed(closeError);
            }
            throw failure;
        }

        if (nextLine == null) {
            state = State.EXHAUSTED;
            try {
                closeReader();
            } catch (IOException closeError) {
                state = State.FAILED;
                failure = new UncheckedIOException("Cannot close reader at end of input", closeError);
                throw failure;
            }
            return false;
        }

        buffered = true;
        return true;
    }

    @Override
    public String next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more lines");
        }
        String result = nextLine;
        nextLine = null;
        buffered = false;
        return result;
    }

    @Override
    public void close() throws IOException {
        if (state == State.CLOSED) {
            return;
        }
        state = State.CLOSED;
        nextLine = null;
        buffered = false;
        closeReader();
    }

    private void closeReader() throws IOException {
        if (!readerClosed) {
            readerClosed = true;
            reader.close();
        }
    }
}
```

Place `CloseableIterator` and `LineIterator` in separate Java files or in the same package according to Java conventions. The `CloseableIterator` interface requires importing `java.io.IOException` and `java.util.Iterator`.

### State Analysis

- **OPEN:** the iterator can read more. If no line is buffered, `hasNext()` performs exactly one lookahead read.
- **EXHAUSTED:** EOF reached; the reader is closed and `hasNext()` returns `false`.
- **CLOSED:** the client explicitly cancelled; the buffer is cleared and the reader is closed.
- **FAILED:** reading or closing at EOF failed; the error is stored and rethrown on subsequent calls.

`readerClosed` prevents closing the reader multiple times. It is set before calling `reader.close()` so it does not retry closing if the first close throws an exception. If reading fails, the iterator stores `UncheckedIOException` while attempting to close the reader; any closing error is attached to the read error as a suppressed exception.

This example chooses a fail-fast policy for I/O errors. It does not skip failing lines or automatically retry reading because `BufferedReader` does not provide a reliable checkpoint to retry a failed read.

## Cancelling When the Source Is Blocking

For local files, a read usually completes quickly. With sockets, HTTP streams, or database cursors, a read operation may block. `close()` is only useful if the source supports closing to unblock a pending operation.

Several guidelines:

- Provide a cancellation token or coordinator-side close mechanism if the client needs to cancel from another thread.
- Do not hold a shared lock while waiting on I/O if doing so prevents the cancelling thread from calling `close()`.
- If the API supports interruption, preserve the interrupt flag and propagate the cancellation signal up the call stack.
- Set timeouts on network operations or queries that might wait indefinitely.
- Close resources in `finally` or `try-with-resources`, even when the client stops early.

Do not assume every source cancels instantaneously. The source's documentation should specify whether `close()` wakes up a blocked read operation or only prevents subsequent reads.

## Lazy Streams Also Need Resource Closing

Java Stream supports lazy evaluation for intermediate operations such as `filter` and `map`. The pipeline only executes when there is a terminal operation such as `forEach`, `count`, or `findFirst`.

If a stream is backed by a resource, such as `Files.lines(path)`, use try-with-resources:

```java
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> !line.trim().isEmpty())
         .limit(100)
         .forEach(this::process);
}
```

Terminal operations end the pipeline, but finishing the stream does not automatically replace the responsibility of closing resources. `Stream` implements `AutoCloseable`; `try-with-resources` guarantees closing even if the pipeline stops early or throws an exception.

Intermediate operations should also avoid side effects. A pipeline may execute at a different time from when it is declared. Do not invoke a terminal operation twice on the same stream; a consumed stream cannot be reused.

## Designing Pipelines to Avoid Repeated Execution

A lazy pipeline should separate steps by responsibility:

1. **Source:** read data and manage read position.
2. **Pure transformations:** parse or map data without writing to external systems.
3. **Filtering:** select matching elements using a predicate with stable results.
4. **Side-effect processing:** write to databases, send messages, or update state in an explicit layer.
5. **Checkpoint/ack:** confirm progress after side effects have been committed.

Pipeline example:

```java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    List<Record> records = lines
            .filter(line -> !line.trim().isEmpty())
            .map(this::parseRecord)
            .filter(Record::isValid)
            .collect(Collectors.toList());

    for (Record record : records) {
        repository.saveIfAbsent(record.id(), record);
    }
}
```

The example above collects results into a list before writing, so it uses O(n) memory for the valid records. If the source is large, you can process record by record to save memory, while holding the current record in a variable when retrying and confirming a checkpoint after a successful write.

Do not place `repository.save(...)` inside a mapper or predicate if the pipeline might be recreated, rerun, or evaluated by multiple terminal operations. Transformation steps should be as pure as possible for predictability and testability.

## Testing Errors, Cancellation, and Side Effects

Tests for lazy iterators must verify not only returned values, but also how many times the source is called and the resource lifecycle.

| Case | Expected Result |
|---|---|
| Calling `hasNext()` repeatedly with a buffered element | Returns `true` multiple times while reading the source only once for that element. |
| Calling `next()` after source exhaustion | Throws `NoSuchElementException`. |
| I/O error inside `hasNext()` | Propagates unchecked error, does not pretend to be EOF. |
| Calling `hasNext()` after an error | Rethrows the stored error per the iterator's policy. |
| `close()` before EOF | Releases the reader and prevents further reading. |
| Calling `close()` multiple times | Does not close the resource repeatedly by mistake. |
| Stopping loop with `break` inside try-with-resources | Resource is still closed. |
| Record processing fails after `next()` | Client retains current record for retry; iterator does not re-emit the record on its own. |
| Filter predicate evaluated | Does not repeat side effects; predicate should be pure and candidates cached. |
| Retry with same idempotency key | Storage layer does not produce duplicate side effects per contract. |

JUnit 5 example for `LineIterator`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.io.UncheckedIOException;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LineIteratorTest {
    @Test
    void repeatedHasNextDoesNotReadPastBufferedLine() {
        AtomicInteger reads = new AtomicInteger();
        BufferedReader reader = new BufferedReader(new StringReader("A\nB")) {
            @Override
            public String readLine() throws IOException {
                reads.incrementAndGet();
                return super.readLine();
            }
        };
        LineIterator iterator = new LineIterator(reader);

        assertEquals(true, iterator.hasNext());
        assertEquals(true, iterator.hasNext());
        assertEquals(1, reads.get());
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nextAfterEndThrowsNoSuchElementException() {
        LineIterator iterator = new LineIterator(new BufferedReader(new StringReader("")));

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void readFailureIsNotReportedAsEndOfData() {
        BufferedReader brokenReader = new BufferedReader(new StringReader("")) {
            @Override
            public String readLine() throws IOException {
                throw new IOException("simulated read failure");
            }
        };
        LineIterator iterator = new LineIterator(brokenReader);

        assertThrows(UncheckedIOException.class, iterator::hasNext);
        assertThrows(UncheckedIOException.class, iterator::hasNext);
    }

    @Test
    void closeCancelsFurtherTraversal() throws IOException {
        LineIterator iterator = new LineIterator(
                new BufferedReader(new StringReader("A\nB"))
        );

        iterator.close();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        iterator.close();
    }
}
```

The `repeatedHasNextDoesNotReadPastBufferedLine` test uses a counter to verify that a single lookahead read is cached. The error test uses a fake reader to ensure read errors are not converted into EOF. The close tests verify post-cancellation behavior according to the example's contract.

## Checklist Before Publishing a Lazy Iterator

Before putting an iterator into use, determine:

1. Which work happens when creating the iterator, when calling `hasNext()`, and when calling `next()`?
2. Can `hasNext()` be called multiple times without double-reading or skipping data?
3. Where are source errors thrown and using which exception type?
4. Are errors distinguished from EOF and cancellation?
5. Does the iterator hold resources; who is responsible for closing?
6. What happens when the client executes `break`, throws an exception, or cancels from another thread?
7. Are retries bounded and applied only to transient errors?
8. Are side effects kept out of `hasNext()` and impure transformation steps?
9. Is there an idempotency key, transaction, or checkpoint if processing can be rerun?
10. Have EOF, FAILED, CLOSED states and edge cases been tested?

## Conclusion

A lazy iterator defers reading and transformation until requested by the client, so errors may appear inside `hasNext()` or `next()` instead of at iterator creation time. Cache prefetched elements so repeated `hasNext()` calls do not lose data; distinguish EOF, errors, and cancellation; choose a fail-fast, skip, collect, or bounded retry policy. If the iterator holds resources, provide an explicit closing mechanism and use try-with-resources when early termination is possible. Place side effects in the processing layer, keep the current record when retrying, and use idempotency/checkpoints when avoiding duplicate processing is required. An iterator guarantees element retrieval order; it does not provide exactly-once semantics for external side effects on its own.
