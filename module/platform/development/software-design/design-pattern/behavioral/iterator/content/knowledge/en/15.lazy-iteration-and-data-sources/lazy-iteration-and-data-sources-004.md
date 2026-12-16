# Bounding Prefetch Cost and Side Effects in hasNext()

Traditional iterators usually traverse an in-memory collection, so calling **hasNext()** is cheap and predictable. With lazy data sources such as large files, database cursors, network streams, or paginated APIs, an Iterator may not know the next element until it reads data. In those cases, **hasNext() may perform I/O, wait on the network, decode data, or load part of the data into a buffer**.

Such a design requires clear bounds on cost and side effects. One call to hasNext() may prepare the next element, but repeated calls before next() should not re-read or consume additional data. The Iterator should buffer a bounded amount of data, preserve the prefetched element for next(), define how errors are handled, and let the Client control resource lifecycles on early termination.

## Why Can hasNext() Be Expensive?

With an ArrayList, an Iterator typically just compares a cursor against size. With an external data source, checking whether an element remains may require real work:

| Data Source | Work That May Occur in hasNext() | Cost or Side Effect |
| --- | --- | --- |
| Text file | Reading the next line from BufferedReader | I/O, character decoding, and advancing the reader's read position |
| Database | Calling ResultSet.next() to advance to the next record | Reading data from the driver, possibly waiting on network or server |
| Paginated API | Sending a request to fetch the next page | Network latency, rate limits, query cost |
| Compressed stream | Decompressing another block to find an element | CPU, buffer memory, and potential data errors |
| Remote queue | Polling or receiving a message | Waiting, consuming a message, or interacting with a broker |

Therefore, calling hasNext() is not necessarily a pure, side-effect-free operation. An Iterator integrating a data source must clearly document whether hasNext() can block, read ahead, or call an external service.

## Distinguishing Element Preparation from Element Consumption

The Iterator contract has two distinct operations:

- **hasNext()** indicates whether there is a next element to return.
- **next()** returns the next element and advances the traversal.

A lazy source may have to read ahead to know the answer for hasNext(). Physically reading from the file or source cursor may have already advanced, but at the Iterator interface level, that element must be retained for next() to return. The Client must not lose an element simply because it called hasNext().

A simple lookahead pattern:

~~~text
Unloaded:
  buffered = false
  finished = false

First hasNext():
  read one element from source
  store in buffer
  buffered = true

Subsequent hasNext():
  buffered is already true -> return true, do not read source

next():
  take element from buffer
  clear buffer
  buffered = false
~~~

**The buffer separates lookahead reading state from Client consumption state.** When the buffer already holds an element, hasNext() simply checks state and answers; it performs no additional I/O.

## State Machine for a Prefetching Iterator

A lazy Iterator typically needs at least three states:

| State | Meaning | Behavior of hasNext() |
| --- | --- | --- |
| UNLOADED | No element in buffer and source has not finished | Perform one bounded lookahead read |
| READY | Buffer contains the next element | Return true without reading source |
| DONE | Source has confirmed no elements remain | Return false without reading again |

If the source can raise errors, there should be a separate error state (FAILED). When a lookahead read fails, the Iterator needs a clear policy: end the traversal and store the error to rethrow, or allow controlled retries. Do not accidentally retry an I/O operation whose completion point is unknown, as that can cause duplicate requests or dropped data.

~~~mermaid
stateDiagram-v2
    [*] --> UNLOADED
    UNLOADED --> READY: read one element
    UNLOADED --> DONE: source exhausted
    UNLOADED --> FAILED: read error
    READY --> READY: repeated hasNext
    READY --> UNLOADED: next consumes buffer
    DONE --> DONE: hasNext returns false
    FAILED --> FAILED: rethrow stored error
~~~

The READY state does not change when calling hasNext() multiple times. The state only returns to UNLOADED after next() has returned the buffered element. Once the source reports exhaustion, the DONE state is terminal; subsequent hasNext() calls must not access the source again.

## Implementing PrefetchingIterator with a Single-Element Buffer

The following example wraps a source Iterator and prefetches at most one element. The buffer uses a separate boolean flag, so a null element can still be stored if the source Iterator allows null.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class PrefetchingIterator<E> implements Iterator<E> {
    private final Iterator<? extends E> source;

    private E bufferedElement;
    private boolean buffered;
    private boolean finished;
    private RuntimeException failure;

    public PrefetchingIterator(Iterator<? extends E> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasNext() {
        if (failure != null) {
            throw failure;
        }
        if (buffered) {
            return true;
        }
        if (finished) {
            return false;
        }

        try {
            if (!source.hasNext()) {
                finished = true;
                return false;
            }

            bufferedElement = source.next();
            buffered = true;
            return true;
        } catch (RuntimeException exception) {
            // Do not automatically retry a read that may have already had side effects.
            failure = exception;
            finished = true;
            throw exception;
        }
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        E result = bufferedElement;
        bufferedElement = null;
        buffered = false;
        return result;
    }
}
~~~

Points to note:

1. **Buffer only one element:** auxiliary memory does not grow with total source size.
2. **hasNext() is idempotent when READY:** calling it multiple times does not invoke source.next() again.
3. **next() consumes the buffer:** only after returning the element can the Iterator prefetch the next element.
4. **Do not use null as an end marker:** the buffered flag distinguishes "buffering null" from "no element yet".
5. **Store terminal failures:** if source.hasNext() or source.next() throws a RuntimeException, the Iterator saves the error and rethrows it on subsequent accesses, avoiding implicit retries.
6. **Does not support remove():** the implementation inherits Iterator's default UnsupportedOperationException behavior.

This class assumes the source Iterator can be read ahead without performing an irreversible business action such as acknowledging a message. If source.next() simultaneously acknowledges a message from a broker, calling it inside hasNext() would acknowledge too early relative to when the Client succeeds in processing. For such sources, a separate peek/reserve API or separating receive from acknowledge is needed.

## Why Should You Not Read the Entire Source in hasNext()?

A simple but cost-wrong implementation is loading all data into a List when the Client calls hasNext() for the first time:

~~~java
// Avoid: hasNext() turns lazy traversal into eager loading.
if (!loaded) {
    while (source.hasNext()) {
        allItems.add(source.next());
    }
    loaded = true;
}
return cursor < allItems.size();
~~~

With a large file or an API with millions of records, this approach can:

- Use O(n) memory instead of O(1) or O(pageSize).
- Introduce high latency before the Client receives the first element.
- Send many network requests even though the Client might stop after a few elements.
- Hold connections or resources longer than necessary.
- Lose backpressure benefits because the source is read faster than the processing rate.

A lazy Iterator should only perform the amount of work necessary to determine and hold the next element. With paginated sources, you can buffer one page instead of one element if the API only returns data in pages, but the page size must be bounded and weighed against memory, latency, and API call cost.

## Integrating with Files: Reading One Line Ahead and Managing Resource Closing

Reading the next line from a BufferedReader is a concrete example of hasNext() performing I/O. Calling readLine() advances the reader, so the Iterator must retain the line just read so the next call to next() returns that exact line:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

static Iterator<String> lines(BufferedReader reader) {
    Objects.requireNonNull(reader, "reader");

    return new Iterator<String>() {
        private String nextLine;
        private boolean loaded;
        private boolean finished;
        private UncheckedIOException failure;

        @Override
        public boolean hasNext() {
            if (failure != null) {
                throw failure;
            }
            if (loaded) {
                return true;
            }
            if (finished) {
                return false;
            }

            try {
                nextLine = reader.readLine();
                if (nextLine == null) {
                    finished = true;
                    return false;
                }
                loaded = true;
                return true;
            } catch (IOException exception) {
                failure = new UncheckedIOException(exception);
                finished = true;
                throw failure;
            }
        }

        @Override
        public String next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            String result = nextLine;
            nextLine = null;
            loaded = false;
            return result;
        }
    };
}
~~~

The Client needs to close the reader even when stopping before EOF. Because the Iterator above does not own the reader's lifecycle, the Client uses try-with-resources:

~~~java
Path path = Paths.get("events.log");

try (BufferedReader reader = Files.newBufferedReader(path)) {
    Iterator<String> iterator = lines(reader);

    while (iterator.hasNext()) {
        String line = iterator.next();
        if (line.startsWith("STOP")) {
            break;
        }
        process(line);
    }
}
~~~

When the loop breaks, the try block ends and the reader is closed. There is no need to read until EOF just to release resources. If the Iterator opens the reader internally, the Iterator should also implement AutoCloseable or use a CloseableIterator type so the Client can close it explicitly on early termination.

## Integrating with Database Cursors

With JDBC ResultSet, the **ResultSet.next()** operation both checks whether a record remains and advances the cursor to that record. Therefore, an Iterator wrapping ResultSet can call ResultSet.next() inside hasNext(), save the "current record loaded" state, and then next() reads the columns of the current row:

~~~java
final class ResultSetIterator implements Iterator<Row> {
    private final ResultSet resultSet;
    private boolean loaded;
    private boolean finished;
    private RuntimeException failure;

    ResultSetIterator(ResultSet resultSet) {
        this.resultSet = resultSet;
    }

    @Override
    public boolean hasNext() {
        if (failure != null) {
            throw failure;
        }
        if (loaded) {
            return true;
        }
        if (finished) {
            return false;
        }

        try {
            loaded = resultSet.next();
            if (!loaded) {
                finished = true;
            }
            return loaded;
        } catch (SQLException exception) {
            failure = new UncheckedSQLException(exception);
            finished = true;
            throw failure;
        }
    }

    @Override
    public Row next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        try {
            Row row = readCurrentRow(resultSet);
            loaded = false;
            return row;
        } catch (SQLException exception) {
            failure = new UncheckedSQLException(exception);
            finished = true;
            throw failure;
        }
    }
}
~~~

This is an outline illustrating state management, where Row, readCurrentRow(), and UncheckedSQLException are application-defined types/adapters. A production implementation must decide how to handle SQLException, close ResultSet and Statement, and whether reading columns in next() can fail after the cursor has already advanced.

Do not call ResultSet.next() again while loaded is true. If hasNext() is called multiple times before next(), calling ResultSet.next() again will skip the current record. Keep the loaded flag independent of row data because a column in a record may contain null.

JDBC resources typically include ResultSet, Statement, and Connection. An Iterator should not silently close a Connection owned by the Client. Clearly define which component owns each resource and close them in try-with-resources blocks at the calling layer.

## Integrating Paginated APIs and Bounding Prefetched Elements

Paginated APIs typically return a list of elements along with a token or URL for the next page. An Iterator can hold:

- The list of elements of the current page.
- The index of the next element within the page.
- The next page token.
- A flag indicating whether the source is exhausted.

When the current page runs out, hasNext() can call the API to fetch the next page. After the page is loaded, repeated calls to hasNext() only check the index within the page without calling the API again:

~~~text
Page 1: [A, B]  token = t2
       next() -> A
       next() -> B

hasNext():
       page 1 exhausted -> call API once with token t2
       load page 2: [C, D]
       return true

hasNext() again:
       page 2 still has elements -> return true, no API call
~~~

For APIs that return empty pages while still providing a nextPageToken, the Iterator must continue fetching the next page if the API contract permits. However, an infinite sequence of empty pages can cause a hasNext() call to run forever. There must be attempt limits, deadlines, cancellation, or a move to an asynchronous abstraction if the source may not provide an element promptly.

A per-hasNext() page limit must be designed carefully: Iterator only has two answers, true/false, with no "unknown, try later" state. Returning false while a token still exists would mislead the Client into thinking the source is exhausted. If the next element cannot be determined within a reasonable time budget, an API like Flow.Publisher or a dedicated poll/tryNext interface may be more appropriate than a synchronous Iterator.

## Bounding Cost and Side Effects

A lazy Iterator should establish a clear prefetch budget:

| Resource | Limit to Consider | Reason |
| --- | --- | --- |
| Elements in buffer | One element or a fixed-size batch | Avoid growing memory with unprocessed data |
| Pages prefetched | One page at a time | Limit unnecessary requests and latency |
| I/O wait time | Data source timeout | Prevent hasNext() from blocking indefinitely |
| Retry attempts | Bounded with backoff | Avoid infinite call loops when the service fails |
| Decodes/transformations | Process only needed elements | Avoid precomputing data the Client does not use |
| Open resources | Close on EOF, error, or early Client stop | Prevent file descriptor and connection leaks |

Do not perform irreversible business side effects inside hasNext(), such as recording transactions, acknowledging processed messages, deleting records, or incrementing a "completed" counter. hasNext() can be called multiple times and may be called just to check the interface. If every check mutates business state, Client behavior becomes unpredictable.

Lookahead-supporting side effects such as reading a line, loading a page, or decoding part of the data are acceptable if buffered, bounded, and clearly documented. Processing acknowledgement should happen after the Client successfully processes the element.

## Error Handling and Retry Policies

When hasNext() performs I/O, errors can occur at the exact moment the Client thinks it is merely checking. You must determine:

1. Is the error converted into an unchecked exception or is the Iterator API wrapped by an abstraction that can declare checked exceptions?
2. After an error, is the Iterator in a terminal state or are retries allowed?
3. If retried, could the source have already advanced the cursor or completed the request before the error was reported?
4. Can the request be safely repeated, for example using a fixed page token or an idempotent request?
5. Which resources must be closed when an error occurs?

The PrefetchingIterator example above chooses a terminal policy: save the RuntimeException, mark finished, and rethrow the same error on subsequent accesses. This policy avoids silent retries when it is unknown how far the source advanced. A system that requires retries should implement them at the data source layer using tokens, checkpoints, or idempotency keys, rather than blindly re-invoking source.next() from hasNext().

Do not swallow errors and return false. Returning false means the source is exhausted; if it was actually an I/O failure, the Client will mistakenly believe all data was read completely.

## Testing Cost and Idempotency of hasNext()

Tests should verify both the traversal results and the number of source accesses. You can create an Iterator that counts calls to the source's next():

~~~java
final class CountingIterator<E> implements Iterator<E> {
    private final Iterator<E> delegate;
    int hasNextCalls;
    int nextCalls;

    CountingIterator(Iterator<E> delegate) {
        this.delegate = delegate;
    }

    @Override
    public boolean hasNext() {
        hasNextCalls++;
        return delegate.hasNext();
    }

    @Override
    public E next() {
        nextCalls++;
        return delegate.next();
    }
}
~~~

Test:

~~~java
@Test
void repeatedHasNextPrefetchesOnlyOnce() {
    CountingIterator<String> source =
        new CountingIterator<>(
            Arrays.asList("A", "B").iterator());
    Iterator<String> iterator =
        new PrefetchingIterator<>(source);

    assertTrue(iterator.hasNext());
    assertTrue(iterator.hasNext());
    assertTrue(iterator.hasNext());
    assertEquals(1, source.hasNextCalls);
    assertEquals(1, source.nextCalls);

    assertEquals("A", iterator.next());
    assertEquals(1, source.hasNextCalls);
    assertEquals(1, source.nextCalls);

    assertEquals("B", iterator.next());
    assertEquals(2, source.hasNextCalls);
    assertEquals(2, source.nextCalls);
}
~~~

After three calls to hasNext(), only one element was read from the source. The first next() returns the buffered element without calling source.next() again. Once the Client consumes that element, the next call to next() can trigger a new prefetch.

Other important tests:

| Case | Outcome to Verify |
| --- | --- |
| Empty source | hasNext() returns false and subsequent calls do not re-access the source |
| Single element | Multiple hasNext() calls read the source only once |
| Multiple elements | Each element is returned once, in exact order |
| Null element | Buffer distinguishes valid null from unloaded state |
| Calling next() when exhausted | Throws NoSuchElementException |
| Source throws RuntimeException | Error is propagated; terminal/retry policy is enforced consistently |
| Multiple hasNext() calls after EOF | Does not read the source further |
| Early termination | Resources are closed at the owning layer |
| Paginated source | Each page is requested only once and tokens are not reused outside retry policy |
| Empty page with next token | Does not report source exhaustion just because the current page is empty |

## When Iterator Is No Longer the Right Abstraction

A synchronous Iterator has a simple protocol: hasNext() answers true/false and next() returns the element. This simplicity does not fit every data source:

- If data arrives asynchronously and the Client does not want to block, use **Flow.Publisher** or a reactive API with backpressure.
- If the Client needs non-blocking polling and to distinguish "no data yet" from "finished", use a tryNext/poll API with explicit status.
- If the source requires post-processing acknowledgement, separate element retrieval from acknowledge/commit.
- If the source is very large and splittable, consider Spliterator to describe the source and its splitting capabilities.
- If resource closing needs to be managed, use an abstraction combining Iterator with AutoCloseable and clearly specify ownership.

Do not force an asynchronous source or one with complex transactional state into Iterator by hiding everything inside hasNext(). When a call can block for a long time, make network calls, or perform business acknowledgements, a dedicated contract usually gives the Client better control.

## Checklist for Designing hasNext() on Lazy Sources

- Determine whether hasNext() can perform I/O, block, or decode data.
- Bound the amount of prefetched data to one element or a batch of explicit size.
- Buffer the read element so repeated hasNext() calls do not read the source again.
- Use a separate state flag instead of using null to mark unloaded or exhausted states.
- Transition to DONE when the source confirms EOF so the source is not accessed again.
- Specify whether errors are terminal or retryable; do not implicitly retry operations with unclear side effects.
- Do not acknowledge, commit, or mark processing complete inside hasNext().
- Define timeouts, cancellation, and request limits for network/paginated sources.
- Close resources on EOF, error, or early Client termination according to ownership.
- Test source read counts, repeated hasNext() calls, EOF, errors, and early termination.

hasNext() can prepare the next element for a lazy source, but the cost of preparation must be bounded and the state must be retained. When the buffer, EOF, errors, and resource lifecycles are modeled explicitly, Iterator preserves its familiar interface while avoiding duplicate reads, lost elements, or unintended business side effects.
